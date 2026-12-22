@echo off
rem Copia a base de dados para a pasta backups, com a data no nome.
chcp 65001 >nul
cd /d "%~dp0"
if not exist dados.sqlite3 (
  echo Ainda nao ha dados para copiar.
  pause
  exit /b 1
)
if not exist backups mkdir backups
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmm"') do set DATA=%%d
copy /y dados.sqlite3 "backups\dados_%DATA%.sqlite3" >nul && echo Copia guardada em backups\dados_%DATA%.sqlite3
pause
