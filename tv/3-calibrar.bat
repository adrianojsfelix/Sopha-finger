@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Abre a imagem da camera com os pontos detectados. Teclas: + e - mudam a sensibilidade, Q sai.
.venv\Scripts\python sopha_tv.py calibrar
pause
