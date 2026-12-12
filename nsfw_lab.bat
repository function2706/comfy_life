@echo off
cd /d "%~dp0"
python tools\nsfw_lab.py %*
pause
