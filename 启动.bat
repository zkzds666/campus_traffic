@echo off
chcp 936 >nul
title 校园交通智能感知与预警系统
cd /d "%~dp0"

echo ============================================================
echo   校园交通智能感知与预警系统  v1.0.0
echo ============================================================
echo.

set "PYEXE="
for %%P in (
  "E:\anaconda3\envs\lstm_env\python.exe"
  "E:\anaconda3\python.exe"
  "C:\Users\86135\AppData\Local\Programs\Python\Python311\python.exe"
) do (
  if not defined PYEXE if exist %%P (
    %%P -c "import PyQt5" >nul 2>&1 && set "PYEXE=%%~P"
  )
)

if not defined PYEXE (
  echo [错误] 没有找到装好 PyQt5 的 Python。
  echo.
  echo 解决办法（任选其一）：
  echo   1^) 用 Anaconda Prompt 进入项目目录后执行：
  echo        E:\anaconda3\envs\lstm_env\python.exe -m pip install PyQt5 opencv-python
  echo   2^) 在本窗口执行同样的命令
  echo.
  pause
  exit /b 1
)

echo  Python : %PYEXE%
set "HAS_ULTRA="
"%PYEXE%" -c "import ultralytics" >nul 2>&1 && set "HAS_ULTRA=1"
if defined HAS_ULTRA (
  "%PYEXE%" -c "import ultralytics;print('  真实模型 : 已就绪  ultralytics', ultralytics.__version__)"
) else (
  echo  真实模型 : 未安装 ultralytics，将使用仿真检测模式
)
echo.
echo  启动中...
"%PYEXE%" run.py
if errorlevel 1 (
  echo.
  echo [程序异常退出] 请把上面的报错信息截图保存。
  pause
)
