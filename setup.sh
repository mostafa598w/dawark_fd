#!/bin/sh
python3 -m venv venv && . venv/bin/activate && pip install -r requirements.txt
python manage.py migrate && python manage.py seed_roles
python manage.py seed_demo
python manage.py shell -c "from core.models import User; User.objects.filter(username='admin').exists() or User.objects.create_superuser('admin','admin@dawrak.local','Admin@12345')"
python manage.py runserver
