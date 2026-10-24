@echo off
setlocal
cd /d "%~dp0"

rem Claude Code discovers skills only under .claude\skills.
rem Link it to .agents\skills so both hosts share one copy of the skills.

if not exist ".agents\skills\cfd-case-agent\SKILL.md" (
    echo .agents\skills was not found. Run this from the calculation workspace root. 1>&2
    exit /b 1
)

if exist ".claude\skills\cfd-case-agent\SKILL.md" (
    echo .claude\skills is already available.
    exit /b 0
)

if not exist ".claude" mkdir ".claude"

rem Remove a stale junction left behind after the workspace was moved.
if exist ".claude\skills" rmdir ".claude\skills"
if exist ".claude\skills" (
    echo .claude\skills exists and is not an empty junction. Remove it manually and retry. 1>&2
    exit /b 1
)

mklink /J ".claude\skills" ".agents\skills"
if errorlevel 1 (
    echo Failed to create the .claude\skills junction. 1>&2
    exit /b 1
)
echo Claude Code setup completed.
exit /b 0
