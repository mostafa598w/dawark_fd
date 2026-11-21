"""Queue logic. All mutations run in transactions with row locks (SQL Server: UPDLOCK)."""
from django.db import transaction
from django.utils import timezone
from .models import Booking, QueueSession, QueueTicket

T = QueueTicket.Status


@transaction.atomic
def join_queue(customer, business, service, is_demo=False):
    if not business.allow_multiple_active_tickets and QueueTicket.objects.filter(
        booking__customer=customer, session__business=business, status__in=QueueTicket.ACTIVE
    ).exists():
        raise ValueError("لديك دور فعّال بالفعل في هذا المكان")
    today = timezone.localdate()
    QueueSession.objects.get_or_create(business=business, date=today)
    session = QueueSession.objects.select_for_update().get(business=business, date=today)
    if not session.is_open:
        raise ValueError("الطابور مغلق حالياً")
    session.last_number += 1
    session.save(update_fields=["last_number"])
    booking = Booking.objects.create(customer=customer, business=business, service=service,
                                     booking_type=Booking.Type.QUEUE, is_demo=is_demo)
    return QueueTicket.objects.create(session=session, booking=booking, number=session.last_number)


@transaction.atomic
def call_next(business):
    """Lock the session row first so two staff clicks cannot call two customers."""
    session = QueueSession.objects.select_for_update().filter(
        business=business, date=timezone.localdate()).first()
    if not session:
        return None
    if session.tickets.filter(status__in=[T.CALLED, T.IN_SERVICE]).exists():
        raise ValueError("أنهِ العميل الحالي أولاً")
    ticket = session.tickets.filter(status=T.WAITING).order_by("number").first()
    if ticket:
        ticket.status, ticket.called_at = T.CALLED, timezone.now()
        ticket.save(update_fields=["status", "called_at"])
    return ticket


def people_ahead(ticket):
    return ticket.session.tickets.filter(status__in=[T.WAITING, T.CALLED, T.IN_SERVICE],
                                         number__lt=ticket.number).count()


def estimated_wait_min(ticket):
    """Approximate: sum of service durations of tickets ahead. Never present as exact."""
    ahead = ticket.session.tickets.filter(status__in=[T.WAITING, T.CALLED, T.IN_SERVICE],
                                          number__lt=ticket.number).select_related("booking__service")
    return sum(t.booking.service.duration_min for t in ahead)


def should_move_now(ticket):
    return estimated_wait_min(ticket) <= ticket.session.business.travel_buffer_min


from .models import Notification, User  # noqa: E402

ACTIONS = {"start": ({"CALLED"}, "IN_SERVICE"),
           "complete": ({"CALLED", "IN_SERVICE"}, "COMPLETED"),
           "no_show": ({"CALLED", "WAITING"}, "NO_SHOW"),
           "cancel": ({"WAITING"}, "CANCELLED")}
BOOKING_STATUS = {"COMPLETED": "COMPLETED", "NO_SHOW": "NO_SHOW", "CANCELLED": "CANCELLED"}


@transaction.atomic
def transition(ticket_id, action):
    allowed, new = ACTIONS[action]
    t = QueueTicket.objects.select_for_update().get(pk=ticket_id)  # row lock
    if t.status not in allowed:
        raise ValueError("لا يمكن تنفيذ هذا الإجراء في الحالة الحالية")
    now, t.status = timezone.now(), new
    if new == "IN_SERVICE":
        t.started_at = now
    if new in BOOKING_STATUS:
        t.started_at = t.started_at or now
        t.finished_at = now
        Booking.objects.filter(pk=t.booking_id).update(status=BOOKING_STATUS[new])
    t.save()
    return t


@transaction.atomic
def add_demo(business):
    svc = business.services.filter(is_active=True).first()
    if not svc:
        raise ValueError("أضف خدمة أولاً")
    n = User.objects.filter(username__startswith=f"demo{business.pk}_").count() + 1
    u = User.objects.create_user(f"demo{business.pk}_{n}", first_name=f"عميل تجريبي {n}")
    return join_queue(u, business, svc, is_demo=True)


_orig_call_next = call_next


def call_next(business):  # noqa: F811  (wraps the locked version and notifies the customer)
    t = _orig_call_next(business)
    if t:
        Notification.objects.create(user=t.booking.customer, kind="CALLED", title="جه دورك! 🔔",
                                    body=f"اتفضل على {business.name} — رقمك {t.number}")
    return t
