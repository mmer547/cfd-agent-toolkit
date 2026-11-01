# Agent adaptation of mmer547/OpenFOAM_bat_installer at e46c67cc63a2c21c906d6777ccd81bcfa01932f4.
# Original files and notices: ../vendor. Never invoke this internal worker directly.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateSet('foundation', 'openfoam-com')][string] $Edition,
    [Parameter(Mandatory = $true)][string] $Version,
    [Parameter(Mandatory = $true)][string] $LinuxUser,
    [Parameter(Mandatory = $true)][string] $DistributionName,
    [Parameter(Mandatory = $true)][string] $ResultPath
)

[Console]::InputEncoding = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
# PS 7 can turn expected native nonzero returns into exceptions. Check explicitly.
$PSNativeCommandUseErrorActionPreference = $false

function Invoke-Wsl {
    param([string] $Command, [string] $User = 'root')
    $normalizedCommand = $Command.Replace("`r`n", "`n").Replace("`r", "`n")
    # Windows PowerShell 5 strips embedded quotes when building native argv.
    # Preserve them so repository URLs and shell tests reach bash as one script.
    $nativeCommand = $normalizedCommand
    if ($PSVersionTable.PSVersion.Major -le 5 -or $PSNativeCommandArgumentPassing -eq 'Legacy') {
        $nativeCommand = $normalizedCommand.Replace('"', '\"')
    }
    & wsl.exe --distribution $DistributionName --user $User -- bash -lc $nativeCommand
    if ($LASTEXITCODE -ne 0) {
        throw "WSL command failed (exit $LASTEXITCODE)."
    }
}

function Save-Result {
    param([string] $Status, [string] $Message = '')
    $value = [ordered]@{
        status = $Status
        distribution = $DistributionName
        linux_user = $LinuxUser
        bashrc = $OpenFoamEtc
        project_version = $ProjectVersion
        password = 'locked'
        error = $Message
    }
    [IO.File]::WriteAllText($ResultPath, ($value | ConvertTo-Json) + "`n", [Text.UTF8Encoding]::new($false))
}

$Created = $false
try {
    $reserved = @('root','daemon','bin','sys','sync','games','man','lp','mail','news',
        'uucp','proxy','www-data','backup','list','irc','_apt','nobody',
        'systemd-network','systemd-timesync','messagebus','syslog')
    if ($LinuxUser -cnotmatch '^[a-z_][a-z0-9_-]{0,31}$' -or $LinuxUser -in $reserved) {
        throw 'Invalid or reserved Linux user name.'
    }
    if ($Edition -eq 'foundation') {
        if ($Version -cnotmatch '^[1-9][0-9]?$') { throw 'Invalid Foundation version.' }
        $BaseName = "OpenFOAM-Foundation-$Version"
        $OpenFoamPackage = "openfoam$Version"
        $OpenFoamEtc = "/opt/openfoam$Version/etc/bashrc"
        $ProjectVersion = $Version
    }
    else {
        if ($Version -cnotmatch '^[0-9]{2}(06|12)$') { throw 'Invalid OpenCFD version.' }
        $BaseName = "OpenFOAM-Keysight-v$Version"
        $OpenFoamPackage = "openfoam$Version-default"
        $OpenFoamEtc = "/usr/lib/openfoam/openfoam$Version/etc/bashrc"
        $ProjectVersion = "v$Version"
    }
    if ($DistributionName -cnotmatch ('^' + [regex]::Escape($BaseName) + '(-[2-9][0-9]*|-1[0-9]+)?$')) {
        throw 'Distribution name does not match the requested edition/version.'
    }
    if (-not [IO.Path]::IsPathRooted($ResultPath) -or (Test-Path -LiteralPath $ResultPath)) {
        throw 'ResultPath must be an absolute, unused file path.'
    }

    Write-Host '[1/7] Checking WSL readiness and name collision...'
    & wsl.exe --status
    if ($LASTEXITCODE -ne 0) { throw 'WSL is not ready; enable it and restart Windows before retrying.' }
    $helpText = ((& wsl.exe --help 2>&1) -join "`n") -replace [char]0, ''
    if ($LASTEXITCODE -ne 0 -or $helpText -notmatch '(?m)--name\b') {
        throw 'WSL needs an update for custom --name support.'
    }
    $namesOutput = & wsl.exe --list --all --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Cannot list WSL distributions; refusing installation.' }
    $names = @($namesOutput | ForEach-Object { ($_ -replace [char]0, '').Trim() })
    if ($names -contains $DistributionName) { throw "Distribution already exists: $DistributionName" }
    Save-Result 'creating'

    Write-Host "[2/7] Installing Ubuntu-24.04 as $DistributionName (WSL2)..."
    & wsl.exe --install Ubuntu-24.04 --name $DistributionName --version 2 --no-launch
    if ($LASTEXITCODE -ne 0) { throw "Ubuntu installation failed (exit $LASTEXITCODE); retain any partial WSL state." }
    $Created = $true
    Save-Result 'created'

    Write-Host "[3/7] Creating Linux user $LinuxUser with locked password..."
    Invoke-Wsl @"
set -e
if id -u '$LinuxUser' >/dev/null 2>&1; then
    echo 'Requested Linux user already exists; refusing to reuse it.' >&2
    exit 45
fi
useradd --create-home --shell /bin/bash '$LinuxUser'
passwd --lock '$LinuxUser'
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y sudo ca-certificates wget software-properties-common
usermod -aG sudo '$LinuxUser'
"@

    Write-Host '[4/7] Configuring the official OpenFOAM package repository...'
    if ($Edition -eq 'foundation') {
        Invoke-Wsl @'
set -e
add-apt-repository -y universe
wget -qO /etc/apt/trusted.gpg.d/openfoam.asc https://dl.openfoam.org/gpg.key
rm -f /etc/apt/sources.list.d/*dl_openfoam_org*list
add-apt-repository -y "http://dl.openfoam.org/ubuntu main dev"
apt-get update
'@
    }
    else {
        Invoke-Wsl @'
set -e
add-apt-repository -y universe
wget -qO /tmp/openfoam-add-debian-repo.sh https://dl.openfoam.com/add-debian-repo.sh
bash /tmp/openfoam-add-debian-repo.sh
rm -f /tmp/openfoam-add-debian-repo.sh
apt-get update
'@
    }

    Write-Host "[5/7] Checking and installing $OpenFoamPackage (may take time)..."
    Invoke-Wsl @"
set -e
if ! apt-cache show '$OpenFoamPackage' >/dev/null 2>&1; then
    echo 'Requested package is not available for Ubuntu 24.04: $OpenFoamPackage' >&2
    exit 44
fi
DEBIAN_FRONTEND=noninteractive apt-get install -y '$OpenFoamPackage'
"@

    Write-Host '[6/7] Setting the environment and default Linux user...'
    Invoke-Wsl @"
set -e
grep -qxF '. $OpenFoamEtc' /home/$LinuxUser/.bashrc || printf '\n. $OpenFoamEtc\n' >> /home/$LinuxUser/.bashrc
mkdir -p /home/$LinuxUser/OpenFOAM/$LinuxUser-$ProjectVersion/run
chown -R $LinuxUser`:$LinuxUser /home/$LinuxUser
printf '[boot]\nsystemd=true\n\n[user]\ndefault=%s\n' $LinuxUser > /etc/wsl.conf
"@

    Write-Host '[7/7] Verifying the exact OpenFOAM version as the Linux user...'
    Invoke-Wsl -User $LinuxUser -Command @"
set -e
. $OpenFoamEtc
test "`$WM_PROJECT_VERSION" = '$ProjectVersion'
test -n "`$WM_PROJECT_DIR"
command -v blockMesh >/dev/null
blockMesh -help >/dev/null 2>&1
"@
    & wsl.exe --terminate $DistributionName
    if ($LASTEXITCODE -ne 0) { throw 'Cannot terminate new WSL to apply its default user; inspect before configuring.' }
    Save-Result 'verified'
    Write-Host "Verified: $DistributionName; password locked. Set it locally with root passwd when needed."
    exit 0
}
catch {
    $failure = $_.Exception.Message
    if ($Created) { Write-Host "Retained newly created WSL: $DistributionName" }
    # Save only to the caller's unused result path or our own checkpoint.
    if ($ResultPath -and [IO.Path]::IsPathRooted($ResultPath) -and ($Created -or -not (Test-Path -LiteralPath $ResultPath))) {
        Save-Result 'failed' $failure
    }
    Write-Host "Error: $failure"
    exit 1
}
