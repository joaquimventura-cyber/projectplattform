@echo off
rem Liga o assistente de IA: pede a chave da API do Claude e guarda-a no ficheiro .env deste computador.
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Corra primeiro instalar.bat
  pause
  exit /b 1
)
.venv\Scripts\python manage.py configurar_ia
pause
