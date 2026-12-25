@echo off
cd /d "%~dp0"
start "Bibliotheque" cmd /k python bibliotheque.py "C:\Users\wilst\Documents"
start "Jarvis" cmd /k python jarvis_server.py
timeout /t 2 >nul
start "" "oui-oui.html"
