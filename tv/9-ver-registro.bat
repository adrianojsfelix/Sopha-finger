@echo off
cd /d "%~dp0"
if exist sopha.log ( start "" notepad sopha.log ) else ( echo Ainda nao tem registro. O modo automatico esta ligado? & pause )
