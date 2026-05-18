@echo off
echo Starting Django Web Server...
cd /d "%~dp0"
python manage.py runserver
pause
