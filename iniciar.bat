@echo off
rem Abre a plataforma no browser. Feche esta janela para a desligar.
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo Corra primeiro instalar.bat
  pause
  exit /b 1
)
echo A plataforma esta em http://127.0.0.1:8000  (feche esta janela para a desligar)
start "" http://127.0.0.1:8000/
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
pause
