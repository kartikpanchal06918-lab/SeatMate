@echo off
setlocal
cd /d "%~dp0"
echo [1/7] Creating Python 3.11 virtual environment...
py -3.11 -m venv venv
if errorlevel 1 goto error
call venv\Scripts\activate.bat
echo [2/7] Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 goto error
if not exist .env copy .env.example .env
echo [3/7] Creating database migrations...
python manage.py makemigrations movies bookings support
if errorlevel 1 goto error
echo [4/7] Applying database migrations...
python manage.py migrate
if errorlevel 1 goto error
echo [5/7] Creating administrator account...
python manage.py createsuperuser
if errorlevel 1 goto error
echo [6/7] Adding demo movies and cinema data...
python manage.py seed_demo
if errorlevel 1 goto error
echo [7/7] Starting SeatMate...
python manage.py runserver
goto end
:error
echo Setup stopped because a command failed. Read the error above and follow README.md.
:end
pause
