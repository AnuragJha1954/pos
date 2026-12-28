from datetime import timedelta
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from v1.models import (
    Category,
    Company,
    Order,
    Outlet,
    Plan,
    PlanAssignment,
    Product,
    ProductVariant,
)
from v1.templatetags.mantra_admin_tags import group_admin_models

User = get_user_model()

TEST_CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
}


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class AdminDesignTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="admin_super",
            email="super@mantrademo.in",
            password="AdminPassword@123",
            phone_number="9999990001",
        )

    def _seed_sample_data(self):
        today = timezone.localdate()
        now = timezone.localtime()
        plan, _ = Plan.objects.get_or_create(
            plan_name="Basic",
            price_tenure="annually",
            defaults={"plan_price": Decimal("10000.00"), "permissions": {}},
        )
        company = Company.objects.create(name="Design Test Cafe", gst_in="29DESGN0000A1Z1")
        outlet = Outlet.objects.create(
            company=company,
            gst_number="29DESGN0000A1Z1",
            outlet_name="Design Outlet",
            address="MG Road",
            is_active=True,
        )
        owner = User.objects.create_user(
            username="des_owner",
            email="des_owner@example.com",
            password="Password@123",
            phone_number="9999990002",
            company=company,
            role="manager",
        )
        PlanAssignment.objects.create(
            user=owner,
            plan=plan,
            status="active",
            valid_till=today + timedelta(days=5),
        )
        cat = Category.objects.create(outlet=outlet, name="Mains")
        prod = Product.objects.create(outlet=outlet, category=cat, name="Paneer", price=Decimal("200.00"))
        ProductVariant.objects.create(product=prod, name="Full", price=Decimal("200.00"))

        Order.objects.create(
            outlet=outlet,
            order_number="DESORD001",
            order_date=now,
            total_price=Decimal("1980.50"),
            gst=Decimal("94.31"),
            status="settled",
            payment_status="success",
        )
        Order.objects.create(
            outlet=outlet,
            order_number="DESORD002",
            order_date=now,
            total_price=Decimal("500.00"),
            gst=Decimal("0.00"),
            status="pending",
            payment_status="pending",
        )
        # Draft and cancelled must not count in orders_today or sales_today
        Order.objects.create(
            outlet=outlet,
            order_number="DESORD003",
            order_date=now,
            total_price=Decimal("300.00"),
            gst=Decimal("0.00"),
            status="cancelled",
        )
        return company, outlet, prod, owner

    def test_1_login_page_has_logo(self):
        res = self.client.get("/admin/login/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "logo-on-light.png")
        self.assertContains(res, "Sign in to MantraPOS Admin")
        self.assertNotContains(res, 'id="nav-sidebar"')

    def test_2_home_page_empty_and_with_data(self):
        self.client.force_login(self.superuser)
        res_empty = self.client.get("/admin/")
        self.assertEqual(res_empty.status_code, 200)
        self.assertContains(res_empty, "MantraPOS Admin")
        self.assertContains(res_empty, "No orders yet.")
        self.assertContains(res_empty, 'id="nav-sidebar"')
        self.assertContains(res_empty, "mantra_admin/admin.js")
        self.assertContains(res_empty, "Companies")
        self.assertContains(res_empty, "Categories")

        self._seed_sample_data()
        res_data = self.client.get("/admin/")
        self.assertEqual(res_data.status_code, 200)
        self.assertContains(res_data, "DESORD001")

    def test_3_every_registered_model_list_and_add_pages(self):
        self.client.force_login(self.superuser)
        for model in admin.site._registry:
            opts = model._meta
            changelist_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
            add_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_add")

            res_list = self.client.get(changelist_url)
            self.assertEqual(res_list.status_code, 200, f"List failed for {opts.label}: {res_list.status_code}")

            res_add = self.client.get(add_url)
            self.assertIn(res_add.status_code, (200, 403), f"Add failed for {opts.label}: {res_add.status_code}")

    def test_4_edit_pages_order_product_company_user(self):
        company, outlet, prod, owner = self._seed_sample_data()
        order = Order.objects.first()
        self.client.force_login(self.superuser)

        for opts, pk in [
            (Order._meta, order.id),
            (Product._meta, prod.id),
            (Company._meta, company.id),
            (User._meta, owner.id),
        ]:
            url = reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[pk])
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f"Edit failed for {opts.label}: {res.status_code}")

    def test_5_every_registered_model_appears_once_in_grouped_menu(self):
        rf = self.client.request().wsgi_request
        rf.user = self.superuser
        app_list = admin.site.get_app_list(rf)
        groups = group_admin_models(app_list)

        seen = []
        for g in groups:
            for m in g["models"]:
                seen.append((m["app_label"], m["object_name"]))

        expected = [(m._meta.app_label, m._meta.object_name) for m in admin.site._registry]
        self.assertEqual(len(seen), len(expected))
        self.assertEqual(set(seen), set(expected))

    def test_6_staff_user_with_one_model_perm_sees_only_that_model(self):
        self._seed_sample_data()
        staff = User.objects.create_user(
            username="limited_staff",
            email="limited@mantrademo.in",
            password="Password@123",
            phone_number="9999990009",
            is_staff=True,
        )
        ct = ContentType.objects.get_for_model(Company)
        perm = Permission.objects.get(content_type=ct, codename="view_company")
        staff.user_permissions.add(perm)

        self.client.force_login(staff)
        res = self.client.get("/admin/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Companies")
        self.assertNotContains(res, "Sales today")
        self.assertNotContains(res, "Orders today")
        self.assertNotContains(res, "DESORD001")

    def test_7_home_page_kpi_numbers_accurate(self):
        self._seed_sample_data()
        self.client.force_login(self.superuser)
        res = self.client.get("/admin/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "₹1,980.50")
        # Orders today excludes cancelled -> 2 (settled + pending)
        html = res.content.decode("utf-8")
        self.assertIn("Orders today</div>\n        <div class=\"m-kpi-value\">2</div>", html.replace("\r\n", "\n"))
