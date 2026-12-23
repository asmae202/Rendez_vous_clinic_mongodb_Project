@echo off
rem Lance l'application CliniqueFlow. Les 3 serveurs doivent deja tourner.
cd /d "%~dp0"
python -m streamlit run app.py
pause
