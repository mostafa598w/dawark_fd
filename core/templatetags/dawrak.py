from django import template
register = template.Library()
AR = {"WAITING": "في الانتظار", "CALLED": "تم النداء", "IN_SERVICE": "جاري الخدمة",
      "COMPLETED": "مكتمل", "CANCELLED": "ملغي", "NO_SHOW": "لم يحضر",
      "CONFIRMED": "مؤكد", "PENDING": "قيد المراجعة", "APPROVED": "معتمد",
      "SUSPENDED": "موقوف", "REJECTED": "مرفوض"}

@register.filter
def ar_status(v):
    return AR.get(str(v), v)
