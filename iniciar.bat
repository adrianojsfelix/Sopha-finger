@echo off
REM Abre o Sopha Finger num servidor local (o YouTube nao toca videos abertos direto do arquivo).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0servidor.ps1" -Port 8765
