from django.contrib import messages
from django.db.models import Avg, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from . import queue_service as qs
from .audit import audit
from .forms import BusinessCreateForm, BusinessSettingsForm, ServiceForm, StaffForm
from .models import Booking, Business, BusinessStaff, QueueTicket, Service
from .permissions import owned_business_or_404, owner_required

T = QueueTicket.Status


@owner_required
def owner_dashboard(request):
    today, rows = timezone.localdate(), []
    for b in request.user.businesses.select_related("category"):
        tickets = list(QueueTicket.objects.filter(session__business=b, session__date=today)
                       .select_related("booking__customer", "booking__service").order_by("number"))
        rows.append({"b": b, "total": len(tickets), "services": b.services.count(),
                     "queue": [t for t in tickets if t.status in QueueTicket.ACTIVE],
                     "waiting": sum(t.status == T.WAITING for t in tickets),
                     "done": sum(t.status == T.COMPLETED for t in tickets),
                     "all_done": Booking.objects.filter(business=b, status="COMPLETED").count(),
                     "rating": b.reviews.aggregate(a=Avg("rating"))["a"]})
    return render(request, "dashboards/owner.html", {"rows": rows})


@owner_required
@require_POST
def queue_action(request, bid, action):
    b = owned_business_or_404(request.user, bid)
    try:
        if action == "call-next":
            t = qs.call_next(b)
            messages.success(request, f"تم نداء الرقم {t.number}") if t else messages.info(request, "مفيش حد في الانتظار")
        elif action == "add-demo":
            t = qs.add_demo(b)
            messages.success(request, f"تمت إضافة عميل تجريبي برقم {t.number}")
        else:
            return redirect("owner_dashboard")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("owner_dashboard")


@owner_required
@require_POST
def ticket_action(request, tid, action):
    t = get_object_or_404(QueueTicket, pk=tid, session__business__owner=request.user)  # ownership check
    if action not in ("start", "complete", "no_show"):
        return redirect("owner_dashboard")
    try:
        qs.transition(t.pk, action)
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("owner_dashboard")


@owner_required
def manage(request, bid):
    b = owned_business_or_404(request.user, bid)
    sf, svf, stf = BusinessSettingsForm(instance=b), ServiceForm(), StaffForm()
    if request.method == "POST":
        which = request.POST.get("form")
        if which == "settings":
            sf = BusinessSettingsForm(request.POST, instance=b)
            ok = sf.is_valid() and sf.save()
        elif which == "service":
            svf = ServiceForm(request.POST); ok = svf.is_valid()
            if ok:
                s = svf.save(commit=False); s.business = b; s.save()
        elif which == "staff":
            stf = StaffForm(request.POST); ok = stf.is_valid()
            if ok:
                s = stf.save(commit=False); s.business = b; s.save()
        else:
            ok = False
        if ok:
            audit(request.user, f"update_{which}", b)
            messages.success(request, "تم الحفظ ✅")
            return redirect("manage_business", bid=b.pk)
    return render(request, "owner/manage.html", {"b": b, "sf": sf, "svf": svf, "stf": stf,
                                                 "services": b.services.all(), "staff": b.staff.all()})


@owner_required
@require_POST
def service_toggle(request, pk):
    s = get_object_or_404(Service, pk=pk, business__owner=request.user)
    s.is_active = not s.is_active; s.save(update_fields=["is_active"])
    return redirect("manage_business", bid=s.business_id)


@owner_required
@require_POST
def service_delete(request, pk):
    s = get_object_or_404(Service, pk=pk, business__owner=request.user)
    try:
        s.delete()
    except ProtectedError:
        s.is_active = False; s.save(update_fields=["is_active"])
        messages.info(request, "الخدمة عليها حجوزات سابقة فتم إيقافها بدل حذفها")
    return redirect("manage_business", bid=s.business_id)


@owner_required
@require_POST
def staff_delete(request, pk):
    s = get_object_or_404(BusinessStaff, pk=pk, business__owner=request.user)
    s.delete()
    return redirect("manage_business", bid=s.business_id)


@owner_required
def owner_bookings(request, bid):
    b = owned_business_or_404(request.user, bid)
    bookings = b.bookings.select_related("customer", "service").order_by("-created_at")[:100]
    return render(request, "owner/bookings.html", {"b": b, "bookings": bookings})


@owner_required
@require_POST
def owner_booking_set(request, pk, status):
    bk = get_object_or_404(Booking, pk=pk, business__owner=request.user, booking_type="APPOINTMENT")
    if status in ("COMPLETED", "NO_SHOW", "CANCELLED") and bk.status == "CONFIRMED":
        bk.status = status; bk.save(update_fields=["status"])
    return redirect("owner_bookings", bid=bk.business_id)


@owner_required
def create_business(request):
    form = BusinessCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        b = form.save(commit=False)
        b.owner, b.status = request.user, Business.Status.PENDING  # needs admin approval
        b.save()
        name = form.cleaned_data.get("first_service_name")
        if name:
            Service.objects.create(business=b, name=name,
                                   duration_min=form.cleaned_data.get("first_service_duration") or 15)
        audit(request.user, "business_create", b)
        messages.success(request, "تم تسجيل نشاطك ✅ هيظهر للعملاء بعد اعتماد الإدارة. كمّل إضافة الخدمات والموظفين.")
        return redirect("manage_business", bid=b.pk)
    return render(request, "owner/create.html", {"form": form, "first": not request.user.businesses.exists()})
