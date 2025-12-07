@echo off
echo ========================================
echo Business Analytics Dashboard Setup
echo ========================================
echo.

echo Step 1: Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)

echo Step 2: Activating virtual environment...
call venv\Scripts\activate.bat

echo Step 3: Upgrading pip...
python -m pip install --upgrade pip

echo Step 4: Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

echo.
echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo Next steps:
echo 1. Create .env file (copy from .env.example)
echo 2. Configure database settings in .env
echo 3. Run: python manage.py makemigrations
echo 4. Run: python manage.py migrate
echo 5. Run: python manage.py createsuperuser
echo 6. Run: python manage.py collectstatic --noinput
echo 7. Run: python manage.py runserver
echo.
echo Don't forget to activate the virtual environment:
echo   venv\Scripts\activate
echo.
pause

