from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),  # raw Django admin, superusers only
    path("", include("core.urls")),
]
