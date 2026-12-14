@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Python 설치 또는 인터넷 연결을 확인해 주세요.
  pause
  exit /b 1
)
start http://localhost:8000
python app.py
pause
