@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title MusicCover Studio

rem ============================================================
rem MusicCover Studio - Windows 启动器（双击即可；也可在终端运行）
rem
rem 定位 Python 的顺序（选第一个能 import webview 的解释器）：
rem   1) 环境变量 MUSIC_COVER_PYTHON
rem   2) engines\app-venv\Scripts\python.exe   （setup_windows.ps1 安装的主程序环境）
rem   3) engines\uvr-venv\Scripts\python.exe
rem   4) .venv\Scripts\python.exe、venv\Scripts\python.exe
rem   5) ..\envs\uvr\Scripts\python.exe        （开发机布局 fallback）
rem
rem 若被 SmartScreen 拦截：更多信息 -> 仍要运行。
rem 详细说明见 docs\INSTALL.md。
rem ============================================================

for %%I in ("%~dp0..") do set "ROOT=%%~fI"
cd /d "%ROOT%"

set "PY="
set "NEAR="
call :try_py "%MUSIC_COVER_PYTHON%"
if not defined PY call :try_py "%ROOT%\engines\app-venv\Scripts\python.exe"
if not defined PY call :try_py "%ROOT%\engines\uvr-venv\Scripts\python.exe"
if not defined PY call :try_py "%ROOT%\.venv\Scripts\python.exe"
if not defined PY call :try_py "%ROOT%\venv\Scripts\python.exe"
if not defined PY call :try_py "%ROOT%\..\envs\uvr\Scripts\python.exe"

if not defined PY goto :no_python
if not "%~1"=="" goto :run
if not exist "%ROOT%\web\dist\index.html" goto :no_dist

:run
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

echo MusicCover Studio
echo   仓库根目录: %ROOT%
echo   运行环境  : %PY%
echo   启动中（关闭应用窗口即退出）...
echo.
"%PY%" "%ROOT%\backend\main.py" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    echo [启动失败] 应用退出码 %RC%，请查看上方错误信息。
    pause
)
exit /b %RC%

:try_py
if "%~1"=="" goto :eof
if not exist "%~1" goto :eof
if not defined NEAR set "NEAR=%~1"
"%~1" -c "import webview" >nul 2>&1
if not errorlevel 1 set "PY=%~1"
goto :eof

:no_python
echo.
echo [启动失败] 未找到可用的运行环境（engines\app-venv、engines\uvr-venv、.venv、..\envs\uvr 均不可用）。
if defined NEAR (
    echo   找到 Python 但缺少 pywebview：%NEAR%
    echo   - 推荐运行一键安装：powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
    echo   - 或补装：uv pip install --python "%NEAR%" -r requirements.txt
) else (
    echo   - 请先运行一键安装：powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
    echo   - 或手动指定：set MUSIC_COVER_PYTHON=C:\path\to\python.exe 后重试
)
echo.
pause
exit /b 2

:no_dist
echo.
echo [启动失败] 找不到前端构建产物：%ROOT%\web\dist\index.html
echo   - 正式发布包应已包含 web\dist；请确认仓库完整。
echo   - 开发机请在 web\ 目录执行：bun install ^&^& bun run build
echo.
pause
exit /b 3
