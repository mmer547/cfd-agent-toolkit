# Windows版Codexで使う手順

## 配布物を1回だけ配置する

`distribution/OpenCode-CFD-Agent/`の中身を、複数のCFDケースを置く計算作業フォルダの
直下へ1回だけコピーします。フォルダ名は既存のOpenCode利用者との互換性のため維持していますが、
中身はCodexとOpenCodeの共通配布物です。

```text
C:\CFD-work\
├─ .agents\
│  └─ skills\
├─ .cfd-agent.json
├─ AGENTS.md
└─ cases\
   ├─ case-a\
   │  ├─ 0\（または0.orig、0.org）
   │  ├─ constant\
   │  └─ system\
   └─ case-b\
      ├─ 0\
      ├─ constant\
      └─ system\
```

`.opencode/`、`opencode.json`、`Start-OpenCode.cmd`はOpenCode用です。Codexはこれらを
使用しませんが、同じ作業フォルダに置いても支障はありません。

## WSLとOpenFOAMを設定する

WSLやOpenFOAMがない場合は、作業フォルダをCodexで開き、次のように依頼できます。

```text
$openfoam-wsl-setup を使い、環境を確認してFoundation版14の導入計画を表示してください。
その計画でWSLとOpenFOAMの環境を構築してください。
```

同梱の`OpenFOAM_bat_installer`を基に、専用controllerが独立したUbuntu 24.04 / WSL2を作成します。
既存WSLは削除せず、同名なら連番を付けます。導入・版確認が成功した場合だけ共有providerを更新し、
以前の設定とログを`.cfd-setup/`へ残します。通常のプレビューでは環境を変更しません。
WSL自体の導入・更新には管理者権限やWindows再起動が必要な場合があり、その時点で停止して案内します。
Linuxユーザーはパスワードをロックした状態で作成し、必要ならユーザー自身の端末で設定します。
詳細は[セットアップスキル](distribution/OpenCode-CFD-Agent/.agents/skills/openfoam-wsl-setup/SKILL.md)を参照してください。
配布物を作業フォルダへ配置した場合、次のターンから利用できます。

既存環境を使う場合は、次の設定を確認してください。

共有`.cfd-agent.json`の`providers`で、実PCのWSL distribution名とOpenFOAMのbashrcを
設定します。Codex自身はWindows側で動かし、WSLへのパス変換とCFD utilityの起動は
controllerへ任せます。Codexから`wsl.exe`、`blockMesh`、`mpirun`などを直接実行しません。

```json
"foundation-v14": {
  "distribution": "Ubuntu",
  "bashrc": "/opt/openfoam14/etc/bashrc"
}
```

## Codexを作業フォルダで開始する

Codexデスクトップアプリでは、計算作業フォルダをワークスペースとして開きます。
Codex CLIを別途導入している場合はPowerShellから次を実行します。

```powershell
Set-Location C:\CFD-work
codex
```

Codexは作業フォルダ直下の`.agents/skills`を検出します。スキルが一覧に現れない場合は
Codexを再起動してください。明示的に使う場合はプロンプトで`$cfd-case-agent`または
`$stl-geometry-analyzer`を指定します。通常の日本語依頼から自動選択させることもできます。

## 最初の確認とdry-run

```text
$cfd-case-agent を使い、cases以下のケースを検出して構成を確認してください。
cases/case-aのメッシュ作成計画をdry-runしてください。
cases/case-aのSTLを解析し、メッシュ設定候補を提示してください。セル数上限とメッシュ生成トライ最大回数は先に質問してください。
```

最初に`discover-cases`、`inspect`、`list-commands`、対象workflowの`plan`を実行します。
dry-runではCFD processを起動しません。ケース名や配置の深さに依存せず、辞書構成と
controlDictのvendor/versionからprofileとworkflowを選びます。

## 実行を依頼する

```text
cases/case-aのメッシュを実行してください。セル数上限とメッシュ生成トライ最大回数は先に質問してください。
cases/case-aの計算を実行してください。
cases/case-aとcases/case-bを指定順に1 JOBずつ計算してください。
```

実CFDの開始には明示的な依頼が必要です。複数ケースは指示がなければ全件を事前確認し、
指定順にケース単位で1 JOBずつ実行して、失敗時は後続を開始しません。各ケース内の並列数は
`decomposeParDict`から読み取ります。

## 権限とデータ境界

Codexには計算作業フォルダをワークスペースとして開かせてください。通常の読み書きとdry-runは
その中だけで行い、ケースデータをWeb検索、外部サービス、または作業フォルダ外へ送らないよう
`AGENTS.md`と各SKILL.mdで指定しています。実行時の確認表示はCodex本体のsandbox、approval、
管理ポリシーにも従います。これらを配布物から無効化することはありません。

## メッシュ生成時に指定する上限

セル数上限とメッシュ生成トライ最大回数の固定値はありません。メッシュ生成・最適化の前にエージェントが
未指定の値を質問します。セル数は正の整数または「上限なし」、トライ回数は正の整数で回答してください。今回の依頼で既に指定した値は
そのまま使い、共有・ケース設定や以前の実行値からは補完しません。

セル数を制限する場合は `--max-cells <cells>`、制限しない場合は `--no-max-cells`を使い、
`--max-iterations <iterations>`とともにcontrollerへ渡します。
通常のメッシュ生成は1回のworkflow実行です。メッシュ生成トライ最大回数は、
`optimize-mesh`が設定候補を変えてメッシュ生成を試す上限であり、solverの反復数や
snappyHexMesh内部の反復数ではありません。
ソルバーの反復回数やsnappyHexMesh内部の反復設定を変更するものではありません。
セル数上限は生成結果の受入目標であり、生成途中のセル数を強制停止する設定ではありません。
上限なしでもcheckMeshによる品質判定は維持されます。
一括生成では全ケース共通の値か確認し、異なる場合は全件を事前確認した後、ケース別の指定値で逐次実行します。

最適化では両方の値を `state.json` に保存します。再開には同じ値を明示してください。
上限を変える場合や、両方の値が記録されていない旧履歴から続ける場合は新規実行にします。
状態確認と元の辞書への復旧には上限指定は不要です。

## mm単位のSTLをm単位へ変換する

`$stl-unit-normalizer`を利用できます。mmと確認できたSTLは座標を0.001倍して、
元ファイルを残した別のSTLとして保存します。ASCII・バイナリ形式に対応し、
変換前後の寸法とハッシュを記録します。既存出力は上書きしません。

```text
$stl-unit-normalizer を使い、geometry/raw/part.stl（mm単位）を
cases/case-a/constant/triSurface/part.stlへm単位で変換してください。
```

単位不明のSTLは確認してから変換します。変換済みファイルと.units.jsonを一緒に保持し、
ケース設定側でさらに0.001倍しないよう確認します。変換後の解析には`--units m`を
指定します。STL変換だけではメッシュ生成・CFD計算は開始しません。

## 結果処理スキル

`cfd-postprocess`を追加しています。流速断面（複数座標対応）、任意位置の断面、
断面平均CSV、円筒展開、残差グラフを生成できます。実行はWindows側で行います。

初回のみWindows x64 / Python 3.11で、作業フォルダから次を実行します。

```powershell
python .agents/skills/cfd-postprocess/scripts/setup-postprocess.py --workspace .
```

専用`.venv-postprocess`へ検証済みバージョンをインストールします。環境はPCごとに作成し、
既存環境を別PCへコピーしません。通常の結果処理はネット接続・追加インストールなしで動きます。
オフライン導入はスキル内の`references/setup.md`を参照してください。

依頼例：

```text
$cfd-postprocess を使い、cases/case-aの最新結果からZ=0.1、0.2、0.3の流速断面を作ってください。色範囲は0〜10で統一してください。
cases/case-aの結果をZ方向に0.05間隔で断面平均し、CSVとグラフを出してください。
```

OpenCodeでは`/cfd-postprocess-preview`と`/cfd-postprocess-run`も使用できます。
出力は各ケースの`.cfd-runs/postprocess/<実行ID>/`に保存されます。失敗時はそこで停止し、
完了済みの生成物とログを保持します。指定時刻がなければ近い時刻で代用せず停止します。
比較用の色範囲を省略すると画像ごとの自動調整になります。SurfaceLICへの共通色範囲指定は未対応です。
分割状態の結果は先に再構成し、残差グラフにはfoamLogで生成した`logs/`を用意してください。

## simpleFoam結果からポスト粒子計算

`$cfd-post-particles`は、完了したsimpleFoamケースの最終数値時刻から`U`を、
同じケースの`constant/polyMesh`とともに粒子計算用の`0`時刻へコピーします。
指定した粒径ごとに独立ケースを作り、指定境界から
`icoUncoupledKinematicParcelFoam`を逐次実行します。

利用前に、対象OpenFOAM版で検証済みの粒子ケーステンプレートを作業フォルダ内へ置き、
`constant/kinematicCloudProperties`の境界名と粒径に
`{{INJECTION_PATCH}}`、`{{PARTICLE_DIAMETER_M}}`を指定してください。
粒径はm単位の明示リストで渡します。プレビューではファイルコピーもCFD実行も行いません。
