@echo off
REM Abre o alerta de preco do Bitcoin num servidor local (as notificacoes nao funcionam com o arquivo aberto direto).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0servidor.ps1" -Port 8766 -Page bitcoin.html
