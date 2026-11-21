from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from .models import *
from . import queue_service as qs


class Phase1Tests(TestCase):
    def setUp(self):
        for r in (ROLE_CUSTOMER, ROLE_OWNER, ROLE_ADMIN):
            Group.objects.get_or_create(name=r)
        self.cat = Category.objects.create(name="عيادات")

    def reg(self, username, kind):
        return self.client.post(reverse("register"), {
            "username": username, "first_name": username, "phone": "0100", "email": "a@b.com",
            "password1": "Str0ng!Pass123", "password2": "Str0ng!Pass123", "account_type": kind})

    def test_role_redirects_and_isolation(self):
        self.reg("cust", "customer")
        self.assertRedirects(self.client.get(reverse("home_redirect")), reverse("customer_dashboard"),
                             fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("owner_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)
        self.client.logout()
        self.reg("own", "owner")
        self.assertEqual(self.client.get(reverse("owner_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("customer_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)

    def test_admin_dashboard(self):
        u = User.objects.create_superuser("root", "r@r.com", "pw12345!!")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)

    def test_anonymous_redirected_to_login(self):
        self.assertEqual(self.client.get(reverse("owner_dashboard")).status_code, 302)

    def test_queue_logic(self):
        o = User.objects.create_user("o", password="x"); c1 = User.objects.create_user("c1", password="x")
        c2 = User.objects.create_user("c2", password="x")
        b1 = Business.objects.create(owner=o, category=self.cat, name="A")
        b2 = Business.objects.create(owner=o, category=self.cat, name="B")
        s1 = Service.objects.create(business=b1, name="كشف", duration_min=20)
        s2 = Service.objects.create(business=b2, name="قص", duration_min=10)
        t1 = qs.join_queue(c1, b1, s1); t2 = qs.join_queue(c2, b1, s1)
        self.assertEqual((t1.number, t2.number), (1, 2))
        self.assertEqual(qs.join_queue(c1, b2, s2).number, 1)       # independent queues
        with self.assertRaises(ValueError): qs.join_queue(c1, b1, s1)  # duplicate blocked
        self.assertEqual(qs.people_ahead(t2), 1)
        self.assertEqual(qs.estimated_wait_min(t2), 20)
        called = qs.call_next(b1); self.assertEqual(called.pk, t1.pk)
        with self.assertRaises(ValueError): qs.call_next(b1)        # no 2 called at once


from datetime import timedelta, time
from django.utils import timezone


class Phase23Tests(TestCase):
    def setUp(self):
        for r in (ROLE_CUSTOMER, ROLE_OWNER, ROLE_ADMIN):
            Group.objects.get_or_create(name=r)
        self.cat = Category.objects.create(name="x")
        mk = lambda n, role: (lambda u: (u.groups.add(Group.objects.get(name=role)), u)[1])(User.objects.create_user(n, password="pw12345!!"))
        self.c1, self.c2 = mk("c1", ROLE_CUSTOMER), mk("c2", ROLE_CUSTOMER)
        self.o1, self.o2 = mk("o1", ROLE_OWNER), mk("o2", ROLE_OWNER)
        self.b1 = Business.objects.create(owner=self.o1, category=self.cat, name="B1", status="APPROVED",
                                          opening_time=time(0, 0), closing_time=time(23, 59), working_days="0,1,2,3,4,5,6")
        self.b2 = Business.objects.create(owner=self.o2, category=self.cat, name="B2", status="APPROVED")
        self.s1 = Service.objects.create(business=self.b1, name="s", duration_min=10)
        self.s2 = Service.objects.create(business=self.b2, name="s", duration_min=10)

    def login(self, u):
        self.client.force_login(u)

    def test_book_view_cancel_and_idor(self):
        self.login(self.c1)
        r = self.client.post(reverse("book", args=[self.b1.pk]), {"service": self.s1.pk, "mode": "now"})
        bk = Booking.objects.get(customer=self.c1)
        self.assertRedirects(r, reverse("booking_detail", args=[bk.pk]))
        self.assertEqual(self.client.get(reverse("booking_detail", args=[bk.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("ticket_status", args=[bk.pk])).json()["ahead"], 0)
        # other customer cannot see or cancel it
        self.login(self.c2)
        self.assertEqual(self.client.get(reverse("booking_detail", args=[bk.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("cancel_booking", args=[bk.pk])).status_code, 404)
        self.login(self.c1)
        self.client.post(reverse("cancel_booking", args=[bk.pk]))
        bk.refresh_from_db(); self.assertEqual(bk.status, "CANCELLED")

    def test_appointment_and_service_of_other_business_rejected(self):
        self.login(self.c1)
        when = (timezone.localtime() + timedelta(days=2)).replace(hour=12, minute=0, second=0, microsecond=0)
        self.client.post(reverse("book", args=[self.b1.pk]), {"service": self.s1.pk, "mode": "later", "when": when.strftime("%Y-%m-%dT%H:%M")})
        self.assertEqual(Booking.objects.filter(booking_type="APPOINTMENT").count(), 1)
        r = self.client.post(reverse("book", args=[self.b1.pk]), {"service": self.s2.pk, "mode": "now"})
        self.assertEqual(r.status_code, 404)  # service from another business

    def test_owner_flow_and_isolation(self):
        t = qs.join_queue(self.c1, self.b1, self.s1)
        self.login(self.o2)  # other owner: 404 on everything of b1
        self.assertEqual(self.client.post(reverse("queue_action", args=[self.b1.pk, "call-next"])).status_code, 404)
        self.assertEqual(self.client.post(reverse("ticket_action", args=[t.pk, "complete"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("manage_business", args=[self.b1.pk])).status_code, 404)
        self.login(self.o1)
        self.client.post(reverse("queue_action", args=[self.b1.pk, "call-next"]))
        t.refresh_from_db(); self.assertEqual(t.status, "CALLED")
        self.client.post(reverse("ticket_action", args=[t.pk, "complete"]))
        t.refresh_from_db(); self.assertEqual(t.status, "COMPLETED"); self.assertEqual(t.booking.status, "COMPLETED")
        self.client.post(reverse("queue_action", args=[self.b1.pk, "add-demo"]))
        self.assertTrue(QueueTicket.objects.filter(booking__is_demo=True).exists())
        self.login(self.c1)
        self.client.post(reverse("review", args=[t.booking_id]), {"rating": "5", "comment": "ok"})
        self.assertEqual(Review.objects.count(), 1)

    def test_admin_endpoints(self):
        self.b2.status = "PENDING"; self.b2.save()
        for u in (self.c1, self.o1):
            self.login(u)
            self.assertEqual(self.client.get(reverse("admin_businesses")).status_code, 403)
            self.assertEqual(self.client.post(reverse("admin_business_action", args=[self.b2.pk, "approve"])).status_code, 403)
        adm = User.objects.create_superuser("adm", "a@a.com", "pw12345!!"); self.login(adm)
        for n in ("admin_businesses", "admin_users", "admin_categories", "admin_bookings", "admin_reports"):
            self.assertEqual(self.client.get(reverse(n)).status_code, 200)
        self.client.post(reverse("admin_business_action", args=[self.b2.pk, "approve"]))
        self.b2.refresh_from_db(); self.assertEqual(self.b2.status, "APPROVED")


class OwnerOnboardingTests(TestCase):
    def setUp(self):
        for r in (ROLE_CUSTOMER, ROLE_OWNER, ROLE_ADMIN):
            Group.objects.get_or_create(name=r)
        self.cat = Category.objects.create(name="عيادات")

    def test_owner_registers_then_creates_business(self):
        self.client.post(reverse("register"), {"username": "newown", "first_name": "x", "phone": "1", "email": "a@b.com",
                         "password1": "Str0ng!Pass123", "password2": "Str0ng!Pass123", "account_type": "owner"})
        self.assertRedirects(self.client.get(reverse("home_redirect")), reverse("create_business"), fetch_redirect_response=False)
        r = self.client.post(reverse("create_business"), {
            "category": self.cat.pk, "name": "عيادتي", "description": "", "address": "القاهرة", "city": "القاهرة",
            "phone": "", "opening_time": "09:00", "closing_time": "17:00", "travel_buffer_min": 15,
            "days": ["5", "6", "0"], "first_service_name": "كشف", "first_service_duration": 20})
        b = Business.objects.get(name="عيادتي")
        self.assertRedirects(r, reverse("manage_business", args=[b.pk]), fetch_redirect_response=False)
        self.assertEqual((b.status, b.owner.username, b.working_days), ("PENDING", "newown", "0,5,6"))
        self.assertEqual(b.services.count(), 1)
        self.assertRedirects(self.client.get(reverse("home_redirect")), reverse("owner_dashboard"), fetch_redirect_response=False)
        self.assertNotContains(self.client.get(reverse("search")), "عيادتي")  # hidden until approved

    def test_customer_cannot_create_business(self):
        u = User.objects.create_user("cc", password="x"); u.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("create_business")).status_code, 403)
