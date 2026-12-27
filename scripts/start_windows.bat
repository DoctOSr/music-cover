@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title MusicCover Studio

rem ============================================================
rem MusicCover Studio - Windows 启动器（v0.2 Electron 外壳；双击即可）
rem
rem 启动顺序：
rem   1) 仓库内 Electron（node_modules\electron\dist\electron.exe）
rem   2) release\win-unpacked\MusicCover Studio.exe（npm run dist:win:dir 产物）
rem   3) 都没有 -> 打印安装/构建指引
rem
rem 需要先构建前端 web\dist\index.html（缺失时若有 bun 会尝试自动构建）。
rem 支持参数透传：--debug、--test-js <file>、--headless、--print-runtime、--app-version 等。
rem 发布版用户直接运行 release 下的 setup.exe 安装后从开始菜单/桌面启动，无需本脚本。
rem 详见 docs\INSTALL.md 与 docs\ELECTRON.md。
rem ============================================================

for %%I in ("%~dp0..") do set "ROOT=%%~fI"
cd /d "%ROOT%"
rem 某些 Node 环境会设置 ELECTRON_RUN_AS_NODE，导致 Electron 以 Node 模式运行；启动前清除。
set "ELECTRON_RUN_AS_NODE="

rem Electron/Node 会拒绝 --debug（DEP0062）；统一映射为应用层开关 --mc-debug
set "ARGS=%*"
if defined ARGS set "ARGS=%ARGS:--debug=--mc-debug%"
set "ELECTRON=%ROOT%\node_modules\electron\dist\electron.exe"
if exist "%ELECTRON%" goto :check_dist
set "PACKAGED=%ROOT%\release\win-unpacked\MusicCover Studio.exe"
if exist "%PACKAGED%" goto :run_packaged
goto :no_electron

:check_dist
if not "%~1"=="" goto :run_dev
if exist "%ROOT%\web\dist\index.html" goto :run_dev
where bun >nul 2>&1
if errorlevel 1 goto :no_dist
echo 未找到前端构建产物，正在自动构建（bun run build）...
pushd "%ROOT%\web"
call bun run build
set "BUILD_RC=!ERRORLEVEL!"
popd
if not "!BUILD_RC!"=="0" goto :no_dist
if not exist "%ROOT%\web\dist\index.html" goto :no_dist

:run_dev
set "PYTHONUTF8=1"
echo MusicCover Studio（Electron）
echo   仓库根目录: %ROOT%
echo   启动程序  : %ELECTRON%
echo   启动中（关闭应用窗口即退出）...
echo.
"%ELECTRON%" "%ROOT%" %ARGS%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    echo [启动失败] 应用退出码 %RC%，请查看上方错误信息。
    if "%RC%"=="3" echo   （退出码 3：前端构建产物缺失；请执行 npm run build:web）
    pause
)
exit /b %RC%

:run_packaged
echo MusicCover Studio（已打包版本：release\win-unpacked）
"%PACKAGED%" %ARGS%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    echo [启动失败] 应用退出码 %RC%，请查看上方错误信息。
    pause
)
exit /b %RC%

:no_electron
echo.
echo [启动失败] 未找到 Electron（node_modules\electron 或 release\win-unpacked 均不存在）。
echo.
echo 源码运行/自行构建需要 Node.js 20+ 与 bun：
echo   1^) npm install
echo   2^) cd web ^&^& bun install --frozen-lockfile ^&^& bun run build ^&^& cd ..
echo      （或 npm run build:web）
echo   3^) 双击本脚本，或运行 npm run electron:dev
echo   打包：npm run dist:win（产物在 release\，需在 Windows 上构建）
echo.
echo 普通用户：运行 release\ 下的安装包（MusicCover Studio-*-setup.exe）安装后从开始菜单/桌面启动即可。
echo.
pause
exit /b 2

:no_dist
echo.
echo [启动失败] 找不到前端构建产物：%ROOT%\web\dist\index.html
echo   请在仓库根执行：
echo     cd web ^&^& bun install --frozen-lockfile ^&^& bun run build
echo   或（已装 web 依赖时）：npm run build:web
echo.
pause
exit /b 3
