@echo off
rem Instala a plataforma neste computador (Windows). Pode correr outra vez para actualizar.
chcp 65001 >nul
cd /d "%~dp0"
setlocal

where py >nul 2>nul
if errorlevel 1 (
  echo.
  echo Nao encontrei o Python. Instale o Python 3.13 em https://www.python.org/downloads/
  echo e marque "Add python.exe to PATH" na primeira janela do instalador. Depois corra este ficheiro outra vez.
  pause
  exit /b 1
)

if not exist .venv (
  echo A criar o ambiente Python...
  py -3 -m venv .venv || goto erro
)

echo A instalar as dependencias...
.venv\Scripts\python -m pip install --upgrade pip -q || goto erro
.venv\Scripts\python -m pip install -r requirements.txt -q || goto erro

if not exist .env (
  echo A criar o ficheiro de configuracao .env...
  (
    echo DJANGO_DEBUG=1
    echo DATABASE_URL=sqlite:///dados.sqlite3
  ) > .env
)

echo A preparar a base de dados...
.venv\Scripts\python manage.py migrate --noinput || goto erro

echo.
echo Instalacao concluida. Para abrir a plataforma, faca duplo clique em iniciar.bat
pause
exit /b 0

:erro
echo.
echo Algo correu mal. Copie as mensagens acima e envie-as para analise.
pause
exit /b 1
