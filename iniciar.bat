@echo off
rem Abre a plataforma no browser. Feche esta janela para a desligar.
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Corra primeiro instalar.bat
  pause
  exit /b 1
)
echo A iniciar a plataforma... o browser abre quando estiver pronta.
echo Endereco: http://127.0.0.1:8000   (feche esta janela para a desligar)
echo.
rem Espera (ate 2 minutos) que o servidor responda e so depois abre o browser.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 120;$i++){try{(New-Object Net.Sockets.TcpClient('127.0.0.1',8000)).Close();Start-Process 'http://127.0.0.1:8000/';break}catch{Start-Sleep -Seconds 1}}"
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
echo.
echo A plataforma parou. Se apareceu um erro acima, copie o texto e envie-o para analise.
pause
