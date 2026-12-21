@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Ligando o modo automatico (abre sozinho e escondido quando o Windows inicia)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0automatico.ps1" ligar
echo.
set /p R=Quer que o PC NAO entre em suspensao quando ligado na tomada? (s/n) 
if /i "%R%"=="s" ( powercfg /change standby-timeout-ac 0 & echo Suspensao na tomada desativada. A tela ainda pode apagar normalmente. )
echo.
echo Pronto! Para ver o que ele esta fazendo, use 9-ver-registro.bat
pause
