# رفع دورك على PythonAnywhere (مجاني)
1. سجّل على pythonanywhere.com (Beginner). اسم المستخدم = عنوان موقعك: USER.pythonanywhere.com
2. Files → ارفع dawrak_full.zip. Consoles → Bash:
   unzip dawrak_full.zip && cd dawrak
   mkvirtualenv --python=/usr/bin/python3.12 dawrak-venv
   pip install -r requirements.txt
3. نفّذ (مع env vars كما في ملف WSGI بالأسفل):
   export DJANGO_DEBUG=0 DJANGO_SECRET_KEY='مفتاح-طويل-عشوائي'
   python manage.py migrate && python manage.py seed_roles
   python manage.py createsuperuser      # كلمة سر قوية خاصة بك
   python manage.py seed_demo            # اختياري (بيانات تجريبية)
   python manage.py collectstatic --noinput
4. Web → Add a new web app → Manual configuration → Python 3.12
   Source code: /home/USER/dawrak
   Virtualenv:  /home/USER/.virtualenvs/dawrak-venv
   Static files: URL /static/  ->  /home/USER/dawrak/staticfiles
5. WSGI file: استبدل المحتوى بـ:
   import os, sys
   sys.path.insert(0, '/home/USER/dawrak')
   os.environ['DJANGO_SETTINGS_MODULE'] = 'dawrak.settings'
   os.environ['DJANGO_DEBUG'] = '0'
   os.environ['DJANGO_SECRET_KEY'] = 'نفس-المفتاح-اللي-فوق'
   os.environ['DJANGO_ALLOWED_HOSTS'] = 'USER.pythonanywhere.com'
   os.environ['CSRF_TRUSTED_ORIGINS'] = 'https://USER.pythonanywhere.com'
   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
6. Reload (الزرار الأخضر). افتح https://USER.pythonanywhere.com
