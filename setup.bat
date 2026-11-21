@echo off
chcp 65001 >nul
REM One-click local demo (SQLite). For SQL Server: set DB_ENGINE=mssql and DB_* vars first.
if not exist venv python -m venv venv
call venv\Scripts\activate
pip install -q -r requirements.txt
python manage.py migrate -v0
python manage.py seed_roles
python manage.py seed_demo
python manage.py shell -c "from core.models import User; User.objects.filter(username='admin').exists() or User.objects.create_superuser('admin','admin@dawrak.local','Admin@12345')"
echo.
echo Open http://127.0.0.1:8000
echo Accounts: admin / Admin@12345    customer1 or owner1 / Demo@12345
echo.
python manage.py runserver
