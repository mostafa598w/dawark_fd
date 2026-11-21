from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User


class RegisterForm(UserCreationForm):
    ACCOUNT = [("customer", "عميل"), ("owner", "صاحب نشاط")]
    account_type = forms.ChoiceField(choices=ACCOUNT, initial="customer", label="نوع الحساب")

    class Meta:
        model = User
        fields = ("username", "first_name", "phone", "email")


from .models import Business, Service, BusinessStaff  # noqa: E402

DAYS = [("5", "السبت"), ("6", "الأحد"), ("0", "الاثنين"), ("1", "الثلاثاء"), ("2", "الأربعاء"),
        ("3", "الخميس"), ("4", "الجمعة")]


class BusinessSettingsForm(forms.ModelForm):
    days = forms.MultipleChoiceField(choices=DAYS, widget=forms.CheckboxSelectMultiple,
                                     label="أيام العمل", required=False)

    class Meta:
        model = Business
        fields = ["name", "description", "address", "city", "phone", "opening_time", "closing_time",
                  "travel_buffer_min", "allow_multiple_active_tickets"]
        labels = {"name": "اسم النشاط", "description": "الوصف", "address": "العنوان", "city": "المدينة",
                  "phone": "الهاتف", "opening_time": "وقت الفتح", "closing_time": "وقت الإغلاق",
                  "travel_buffer_min": "وقت الوصول (بالدقائق) لتنبيه «اتحرك الآن»",
                  "allow_multiple_active_tickets": "السماح بأكثر من دور فعّال لنفس العميل"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3}),
                   "opening_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
                   "closing_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M")}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        if self.instance.pk:
            self.fields["days"].initial = self.instance.working_days.split(",")

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.working_days = ",".join(sorted(self.cleaned_data["days"])) or obj.working_days
        if commit:
            obj.save()
        return obj


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ["name", "duration_min", "price"]
        labels = {"name": "اسم الخدمة", "duration_min": "المدة (دقيقة)", "price": "السعر (اختياري)"}


class StaffForm(forms.ModelForm):
    class Meta:
        model = BusinessStaff
        fields = ["name", "job_title"]
        labels = {"name": "الاسم", "job_title": "الوظيفة"}


class BusinessCreateForm(BusinessSettingsForm):
    """Owner onboarding: pick the business type and fill in its details."""
    first_service_name = forms.CharField(max_length=120, required=False, label="أول خدمة (اختياري)")
    first_service_duration = forms.IntegerField(min_value=1, max_value=600, required=False, initial=15,
                                                label="مدة الخدمة بالدقائق")

    class Meta(BusinessSettingsForm.Meta):
        fields = ["category", "name", "description", "address", "city", "phone",
                  "opening_time", "closing_time", "travel_buffer_min"]
        labels = {**BusinessSettingsForm.Meta.labels, "category": "نوع النشاط"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["category"].queryset = Category.objects.filter(is_active=True)
        self.fields["category"].empty_label = "اختار نوع النشاط…"
        self.fields["days"].initial = [d for d, _ in DAYS]
        self.fields["opening_time"].initial = "09:00"
        self.fields["closing_time"].initial = "17:00"
        self.fields["travel_buffer_min"].initial = 15


from .models import Category  # noqa: E402
