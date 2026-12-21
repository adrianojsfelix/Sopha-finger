@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Instalando o Sopha Finger para TV...
where py >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python nao encontrado. Instale o Python 3.12 em https://www.python.org/downloads/
  echo e marque a opcao "Add python.exe to PATH" na primeira tela do instalador.
  echo Depois rode este arquivo de novo.
  pause
  exit /b 1
)
py -3.12 -m venv .venv 2>nul || py -3 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 ( echo. & echo Deu erro na instalacao. & pause & exit /b 1 )
echo.
echo Instalado! Agora rode 2-configurar.bat
pause
