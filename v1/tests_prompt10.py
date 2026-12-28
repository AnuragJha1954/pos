import json
import tempfile
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from PIL import Image
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from v1.models import (
    Category,
    Company,
    Employee,
    Order,
    OrderItem,
    Outlet,
    OutletAccess,
    Plan,
    PlanAssignment,
    Product,
    ProductVariant,
    StockRequest,
)

User = get_user_model()

TEST_CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
}


def _png_file(name="img.png"):
    buf = BytesIO()
    Image.new("RGBA", (16, 16), (234, 88, 12, 255)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class Prompt10Tests(APITestCase):
    def setUp(self):
        self.plan, _ = Plan.objects.get_or_create(
            plan_name="Basic",
            price_tenure="annually",
            defaults={"plan_price": Decimal("10000.00"), "permissions": {}},
        )
        self.company = Company.objects.create(
            name="Prompt10 Cafe",
            gst_in="29PR100000A1Z1",
            gst_enabled=True,
            has_kot=True,
            has_kot_bill=True,
            has_pine_labs=True,
        )
        self.manager = User.objects.create_user(
            username="p10_mgr",
            email="p10_mgr@example.com",
            password="Password@123",
            phone_number="9700000001",
            role="manager",
            company=self.company,
            verified=True,
        )
        self.emp = Employee.objects.create(
            company=self.company,
            user=self.manager,
            first_name="P10",
            last_name="Manager",
            email="p10_mgr@example.com",
            phone_number="9700000001",
            role="manager",
            is_active=True,
        )
        PlanAssignment.objects.create(
            user=self.manager,
            plan=self.plan,
            status="active",
            valid_till=timezone.localdate() + timedelta(days=365),
        )
        self.outlet = Outlet.objects.create(
            company=self.company,
            gst_number="29PR100000A1Z1",
            outlet_name="Prompt10 Main",
            address="MG Road",
            is_active=True,
        )
        OutletAccess.objects.create(employee=self.emp, outlet=self.outlet, permissions={"all": True})
        self.token, _ = Token.objects.get_or_create(user=self.manager)
        self.hdr = f"Token {self.token.key}"
        self.cat = Category.objects.create(outlet=self.outlet, name="Mains")

    def test_1_json_product_with_two_variants(self):
        res = self.client.post(
            f"/v1/panel/api/add_product_with_variant/{self.manager.id}/",
            {
                "name": "Biryani",
                "price": "200.00",
                "outlet": self.outlet.id,
                "category": self.cat.id,
                "is_veg": False,
                "is_gst_inclusive": False,
                "gst_percentage": "5.00",
                "variants": [
                    {"name": "Half", "price": "150.00"},
                    {"name": "Full", "price": "280.00"},
                ],
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res.status_code, 201, res.content)
        data = res.json()
        self.assertEqual(len(data["variants"]), 2)
        self.assertEqual([v["name"] for v in data["variants"]], ["Half", "Full"])
        self.assertEqual([v["name"] for v in data["product"]["variants"]], ["Half", "Full"])
        self.assertTrue(all(v["id"] for v in data["variants"]))
        self.assertEqual(ProductVariant.objects.filter(product_id=data["product"]["id"]).count(), 2)

    def test_2_form_request_with_flat_variants_and_image(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                res = self.client.post(
                    f"/v1/panel/api/add_product_with_variant/{self.manager.id}/",
                    {
                        "name": "Paneer Tikka",
                        "price": "220.00",
                        "outlet": self.outlet.id,
                        "category": self.cat.id,
                        "is_veg": True,
                        "is_gst_inclusive": False,
                        "image": _png_file(),
                        "variants[0][name]": "Regular",
                        "variants[0][price]": "220.00",
                        "variants[1][name]": "Jumbo",
                        "variants[1][price]": "340.00",
                    },
                    format="multipart",
                    HTTP_AUTHORIZATION=self.hdr,
                )
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual([v["name"] for v in res.json()["variants"]], ["Regular", "Jumbo"])

    def test_3_multipart_request_with_variants_json_text(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                res = self.client.post(
                    f"/v1/panel/api/add_product_with_variant/{self.manager.id}/",
                    {
                        "name": "Cold Coffee",
                        "price": "120.00",
                        "outlet": self.outlet.id,
                        "category": self.cat.id,
                        "is_veg": True,
                        "is_gst_inclusive": False,
                        "image": _png_file("coffee.png"),
                        "variants": json.dumps([
                            {"name": "Small", "price": "90.00"},
                            {"name": "Large", "price": "150.00"},
                        ]),
                    },
                    format="multipart",
                    HTTP_AUTHORIZATION=self.hdr,
                )
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual([v["name"] for v in res.json()["variants"]], ["Small", "Large"])

    def test_4_invalid_variant_rolls_back_product(self):
        before_count = Product.objects.count()
        res = self.client.post(
            f"/v1/panel/api/add_product_with_variant/{self.manager.id}/",
            {
                "name": "Rollback Dish",
                "price": "100.00",
                "outlet": self.outlet.id,
                "category": self.cat.id,
                "is_veg": True,
                "is_gst_inclusive": False,
                "variants": [
                    {"name": "Valid", "price": "100.00"},
                    {"name": "MissingPrice"},
                ],
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Product.objects.count(), before_count)

    def test_5_wrong_variants_type_returns_400_and_saves_no_product(self):
        before_count = Product.objects.count()
        for bad_val in ["not-json", {"name": "Half", "price": 100}, 123, ["bad"]]:
            res = self.client.post(
                f"/v1/panel/api/add_product_with_variant/{self.manager.id}/",
                {
                    "name": "Bad Variants Dish",
                    "price": "100.00",
                    "outlet": self.outlet.id,
                    "category": self.cat.id,
                    "is_veg": True,
                    "is_gst_inclusive": False,
                    "variants": bad_val,
                },
                format="json",
                HTTP_AUTHORIZATION=self.hdr,
            )
            self.assertEqual(res.status_code, 400)
            self.assertEqual(res.json(), {"error": True, "detail": {"variants": ["Variants must be a list of objects."]}})
        self.assertEqual(Product.objects.count(), before_count)

    def test_6_orders_and_stock_requests_return_product_and_variant_names(self):
        prod = Product.objects.create(outlet=self.outlet, category=self.cat, name="Dosa", price=Decimal("100.00"))
        var = ProductVariant.objects.create(product=prod, name="Ghee Roast", price=Decimal("140.00"))

        order = Order.objects.create(
            outlet=self.outlet,
            order_number="P10ORD1",
            total_price=Decimal("240.00"),
            gst=Decimal("0.00"),
            status="settled",
        )
        # Product only
        OrderItem.objects.create(order=order, product=prod, quantity=1, price=Decimal("100.00"), total_price=Decimal("100.00"), gst=Decimal("0.00"))
        # Variant only (product=None)
        OrderItem.objects.create(order=order, product=None, product_variant=var, quantity=1, price=Decimal("140.00"), total_price=Decimal("140.00"), gst=Decimal("0.00"))

        res_orders = self.client.get(f"/v1/panel/api/get-orders-list/{self.company.id}/", HTTP_AUTHORIZATION=self.hdr)
        self.assertEqual(res_orders.status_code, 200)
        items = res_orders.json()["orders"][0]["items"]
        self.assertEqual(items[0]["product"], prod.id)
        self.assertEqual(items[0]["product_name"], "Dosa")
        self.assertIsNone(items[0]["product_variant"])
        self.assertIsNone(items[0]["product_variant_name"])

        self.assertIsNone(items[1]["product"])
        self.assertEqual(items[1]["product_name"], "Dosa")
        self.assertEqual(items[1]["product_variant"], var.id)
        self.assertEqual(items[1]["product_variant_name"], "Ghee Roast")

        # Counter create_stock_request (product + variant-only)
        res_sr_create = self.client.post(
            f"/v1/counter/api/stock-requests/{self.outlet.id}/stock-requests/",
            {"products": [prod.id], "variants": [var.id]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_sr_create.status_code, 201, res_sr_create.content)
        sr_created = res_sr_create.json()["stock_requests"]
        self.assertEqual(sr_created[0]["product"], prod.id)
        self.assertEqual(sr_created[0]["product_name"], "Dosa")
        self.assertIsNone(sr_created[0]["product_variant"])
        self.assertIsNone(sr_created[0]["product_variant_name"])

        self.assertIsNone(sr_created[1]["product"])
        self.assertEqual(sr_created[1]["product_name"], "Dosa")
        self.assertEqual(sr_created[1]["product_variant"], var.id)
        self.assertEqual(sr_created[1]["product_variant_name"], "Ghee Roast")

        # Panel get_pending_stock_requests
        res_sr_list = self.client.get(
            f"/v1/panel/api/stock-requests/{self.manager.id}/{self.outlet.id}/pending/",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_sr_list.status_code, 200)
        results = res_sr_list.json()["results"]
        var_rows = [r for r in results if r["product_variant"] == var.id]
        self.assertEqual(len(var_rows), 1)
        self.assertIsNone(var_rows[0]["product"])
        self.assertEqual(var_rows[0]["product_name"], "Dosa")
        self.assertEqual(var_rows[0]["product_variant_name"], "Ghee Roast")

    def test_7_orders_list_query_count_does_not_grow_with_items(self):
        prod = Product.objects.create(outlet=self.outlet, category=self.cat, name="Idli", price=Decimal("50.00"))
        var = ProductVariant.objects.create(product=prod, name="Plate", price=Decimal("50.00"))
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="P10QUERY1",
            total_price=Decimal("50.00"),
            gst=Decimal("0.00"),
            status="settled",
        )
        OrderItem.objects.create(order=order, product=prod, product_variant=var, quantity=1, price=Decimal("50.00"), total_price=Decimal("50.00"), gst=Decimal("0.00"))

        with CaptureQueriesContext(connection) as ctx_small:
            r1 = self.client.get(f"/v1/panel/api/get-orders-list/{self.company.id}/", HTTP_AUTHORIZATION=self.hdr)
        self.assertEqual(r1.status_code, 200)

        for _ in range(10):
            OrderItem.objects.create(order=order, product=None, product_variant=var, quantity=1, price=Decimal("50.00"), total_price=Decimal("50.00"), gst=Decimal("0.00"))

        with CaptureQueriesContext(connection) as ctx_large:
            r2 = self.client.get(f"/v1/panel/api/get-orders-list/{self.company.id}/", HTTP_AUTHORIZATION=self.hdr)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(len(ctx_large), len(ctx_small))

    def test_8_swagger_openapi_schema_has_pinelabs_and_token_security(self):
        res = self.client.get("/apidocs/?format=openapi")
        self.assertEqual(res.status_code, 200, res.content)
        spec = res.json()

        # Token security definition
        self.assertIn("Token", spec.get("securityDefinitions", {}))
        self.assertEqual(
            spec["securityDefinitions"]["Token"],
            {"type": "apiKey", "name": "Authorization", "in": "header"},
        )

        # All 4 Pine Labs paths under tag "Pine Labs" with 200 response schema
        expected_paths = [
            ("/v1/pinelabs/api/transactions/{outlet_id}/initiate/", "post"),
            ("/v1/pinelabs/api/transactions/{outlet_id}/{transaction_id}/status/", "get"),
            ("/v1/pinelabs/api/transactions/{outlet_id}/{transaction_id}/cancel/", "post"),
            ("/v1/pinelabs/api/orders/{order_id}/transaction/", "get"),
        ]
        paths = spec.get("paths", {})
        for path, method in expected_paths:
            self.assertIn(path, paths, f"Missing {path} in OpenAPI spec")
            op = paths[path][method]
            self.assertEqual(op.get("tags"), ["Pine Labs"])
            resp_200 = op["responses"]["200"]
            self.assertIn("schema", resp_200)
