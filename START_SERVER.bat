@echo off
REM Script de démarrage du serveur Metal Concert Finder
REM Double-cliquez sur ce fichier pour lancer le serveur

echo ========================================
echo   Metal Concert Finder - Serveur API
echo ========================================
echo.

cd /d "%~dp0"
cd API_2\backend

echo Demarrage du serveur...
echo.
echo Le serveur sera accessible sur: http://127.0.0.1:8000
echo.
echo Pour arreter le serveur: Fermez cette fenetre ou appuyez sur CTRL+C
echo.
echo ========================================
echo.

python main.py

pause
