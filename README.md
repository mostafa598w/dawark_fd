# Dawrak – Phase 1 (Foundation)
1. Install ODBC Driver 18 for SQL Server; create an empty database `DawrakDB`.
2. `pip install -r requirements.txt`; set env vars (see .env.example).
3. `python manage.py makemigrations core && python manage.py migrate`
4. `python manage.py seed_roles && python manage.py createsuperuser`
   then add the superuser to the `Admin` group.
5. `python manage.py runserver`

link:   https://mostafsayd.pythonanywhere.com/
