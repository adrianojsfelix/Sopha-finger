@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Deixe a TV Samsung ligada. Vai aparecer um aviso nela: aperte PERMITIR no controle.
.venv\Scripts\python sopha_tv.py samsung
pause
