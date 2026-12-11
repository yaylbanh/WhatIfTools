@echo off
rem Bam dup vao file nay de mo app WhatIfTools.
chcp 65001 >nul
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo Chua cai Python. Cai Python 3.11 tro len tu python.org, nho tick "Add python.exe to PATH".
  pause
  exit /b 1
)
python -c "import PySide6; import imageio_ffmpeg" >nul 2>&1
if errorlevel 1 (
  echo Dang cai thu vien giao dien va ghep video, cho vai phut...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Cai PySide6 that bai. Chup man hinh loi nay gui lai.
    pause
    exit /b 1
  )
)
start "" pythonw -m whatif.app
