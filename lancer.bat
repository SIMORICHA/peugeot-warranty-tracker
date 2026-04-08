@echo off
title Peugeot Warranty Tracker
echo ============================================
echo   Peugeot Motocycles - Warranty Tracker
echo ============================================
echo.
echo Demarrage de l'application...
echo.
cd /d "%~dp0"
python -m streamlit run app.py --server.port 8510 --browser.gatherUsageStats false
pause
