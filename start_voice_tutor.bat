@echo off
REM ============================================================
REM  Voice Tutor auto-start launcher
REM  Activates the venv and runs the tutor in the background.
REM ============================================================

REM --- EDIT THESE TWO PATHS if your folders differ ---
set PROJECT_DIR=C:\Navansh\speech-to-text-conversion-bot
set VENV_PYTHON=C:\Navansh\speech-to-text-conversion-bot\venv\Scripts\pythonw.exe

cd /d "%PROJECT_DIR%"

REM pythonw.exe runs with NO console window (silent background).
start "" "%VENV_PYTHON%" "%PROJECT_DIR%\voice_tutor.py"
