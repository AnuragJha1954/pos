import os
import random
import sqlite3
import string
from datetime import time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from PIL import Image, ImageDraw
from rest_framework.authtoken.models import Token

from helpdesk.models import Ticket, TicketMedia
from inventory.models import InventoryItem, StockTransaction, Supplier
from pinelabsapi.models import PineLabsCredential, PineLabsTransaction
from qr.models import (
    AdvertisementBanner,
    OutletTableConfiguration,
    QRCustomization,
    SpecialMenu,
    TableQR,
)
from subscriptions.models import SubscriptionTransaction
from userauth.models import OTPDetails
from v1.models import (
    KOT,
    AddOn,
    Category,
    Company,
    Coupon,
    Customer,
    Employee,
    EmployeeCredentials,
    Expense,
    KOTDevice,
    Menu,
    Order,
    OrderItem,
    OrderPayment,
    Outlet,
    OutletAccess,
    Plan,
    PlanAssignment,
    PrinterConfig,
    Product,
    ProductVariant,
    RazorpayCredential,
    RefundNote,
    StockRequest,
    Table,
)

User = get_user_model()

CATALOG = {
    "Starters": [
        ("Paneer Tikka", "Char-grilled cottage cheese marinated in spiced yogurt", 260, True, [("Half", 160), ("Full", 260)]),
        ("Hara Bhara Kabab", "Spinach, green pea and potato patties with mint chutney", 210, True, None),
        ("Crispy Corn", "Golden fried sweet corn tossed with pepper and scallions", 190, True, None),
        ("Samosa Chaat", "Crushed Punjabi samosas topped with chutneys and curd", 140, True, None),
        ("Chicken 65", "Spicy South Indian style crispy fried chicken", 290, False, [("Half", 170), ("Full", 290)]),
        ("Tandoori Chicken", "Smoky clay-oven roasted chicken with chaat masala", 320, False, [("Half", 320), ("Full", 560)]),
        ("Mutton Seekh Kabab", "Minced spiced lamb skewers roasted in tandoor", 360, False, None),
        ("Aloo Tikki", "Crisp spiced potato medallions served with tamarind dip", 130, True, None),
        ("Dahi Puri", "Crisp puris stuffed with potatoes, yogurt and sev", 120, True, None),
        ("Fish Amritsari", "Carom-spiced gram flour battered fried fish fillets", 340, False, None),
    ],
    "Soups & Salads": [
        ("Tomato Shorba", "Slow-simmered Indian spiced tomato soup with coriander", 140, True, None),
        ("Sweet Corn Veg Soup", "Creamy sweet corn broth with diced garden vegetables", 150, True, None),
        ("Hot & Sour Veg Soup", "Tangy soy-pepper broth loaded with mushrooms and veggies", 160, True, None),
        ("Manchow Chicken Soup", "Spiced Indo-Chinese chicken broth topped with crispy noodles", 180, False, None),
        ("Palak Shorba", "Velvety tempered spinach soup with roasted garlic", 150, True, None),
        ("Kachumber Salad", "Diced cucumber, tomato, onion with lemon and chaat masala", 110, True, None),
        ("Sprouts & Chana Salad", "Protein-rich moong sprouts and chickpeas with herbs", 140, True, None),
        ("Tandoori Paneer Salad", "Grilled paneer cubes over crisp greens and mint dressing", 220, True, None),
        ("Grilled Chicken Salad", "Herb-marinated chicken breast on fresh lettuce and peppers", 250, False, None),
        ("Green Salad", "Freshly sliced seasonal cucumber, carrot, tomato and radish", 95, True, None),
    ],
    "Main Course Veg": [
        ("Paneer Butter Masala", "Cottage cheese simmered in rich tomato-cashew gravy", 290, True, [("Half", 180), ("Full", 290)]),
        ("Dal Makhani", "Black lentils slow-cooked overnight with butter and cream", 260, True, [("Half", 165), ("Full", 260)]),
        ("Kadai Paneer", "Paneer and bell peppers tossed in roasted coriander masala", 280, True, None),
        ("Palak Paneer", "Soft paneer cubes in smooth tempered spinach puree", 275, True, None),
        ("Chole Masala", "Kabuli chickpeas cooked in tangy Amritsari spice blend", 230, True, None),
        ("Aloo Gobi Adraki", "Cauliflower and potatoes sautéed with ginger and cumin", 220, True, None),
        ("Malai Kofta", "Stuffed paneer-potato dumplings in creamy cashew gravy", 295, True, None),
        ("Mix Veg Kolhapuri", "Seasonal vegetables in fiery roasted Kolhapuri masala", 250, True, None),
        ("Dal Tadka", "Yellow lentils tempered with ghee, garlic and red chillies", 210, True, [("Half", 130), ("Full", 210)]),
        ("Bhindi Masala", "Okra stir-fried with caramelized onions and dry mango", 230, True, None),
    ],
    "Main Course Non-Veg": [
        ("Butter Chicken", "Tandoori chicken tikka in velvety tomato-butter gravy", 340, False, [("Half", 210), ("Full", 340)]),
        ("Chicken Tikka Masala", "Charred chicken pieces in spiced onion-tomato masala", 350, False, None),
        ("Kadai Chicken", "Chicken cooked with crushed coriander seeds and capsicum", 330, False, [("Half", 200), ("Full", 330)]),
        ("Mutton Rogan Josh", "Kashmiri style slow-braised lamb in aromatic gravy", 420, False, [("Half", 260), ("Full", 420)]),
        ("Chicken Chettinad", "Peppery Tamil style chicken curry with curry leaves", 340, False, None),
        ("Egg Curry", "Boiled eggs simmered in homestyle spiced onion-tomato gravy", 220, False, None),
        ("Goan Fish Curry", "Coastal coconut and kokum curry with fresh catch", 370, False, None),
        ("Prawn Masala", "Juicy prawns sautéed in coastal onion-garlic masala", 410, False, None),
        ("Chicken Korma", "Mildly spiced chicken in rich cashew and saffron gravy", 335, False, None),
        ("Keema Matar", "Spiced minced mutton cooked with green peas", 390, False, None),
    ],
    "Breads": [
        ("Tandoori Roti", "Whole wheat flatbread baked crisp in clay tandoor", 35, True, None),
        ("Butter Roti", "Whole wheat tandoori roti brushed with melted butter", 45, True, None),
        ("Plain Naan", "Soft leavened refined-flour flatbread from the tandoor", 55, True, None),
        ("Butter Naan", "Classic tandoori naan glazed with salted butter", 65, True, None),
        ("Garlic Naan", "Naan topped with minced garlic and fresh coriander", 80, True, None),
        ("Cheese Naan", "Tandoori naan stuffed with melted cheddar and mozzarella", 110, True, None),
        ("Laccha Paratha", "Flaky multi-layered whole wheat paratha with ghee", 70, True, None),
        ("Aloo Paratha", "Whole wheat flatbread stuffed with spiced mashed potato", 95, True, [("Single", 95), ("Combo (2 Pcs)", 175)]),
        ("Kulcha", "Soft leavened bread baked golden with sesame seeds", 65, True, None),
        ("Missi Roti", "Savory gram flour and wheat flatbread with carom seeds", 55, True, None),
    ],
    "Rice & Biryani": [
        ("Steamed Basmati Rice", "Fluffy long-grain aromatic aged basmati rice", 150, True, [("Half", 95), ("Full", 150)]),
        ("Jeera Rice", "Basmati rice tempered with roasted cumin seeds and ghee", 180, True, [("Half", 110), ("Full", 180)]),
        ("Veg Pulao", "Fragrant basmati rice cooked with mixed vegetables and spices", 210, True, None),
        ("Veg Dum Biryani", "Layered spiced vegetables and saffron rice cooked on dum", 260, True, [("Half", 160), ("Full", 260)]),
        ("Paneer Biryani", "Basmati biryani layered with marinated paneer tikka", 290, True, None),
        ("Chicken Dum Biryani", "Hyderabadi style spiced chicken and saffron basmati dum biryani", 330, False, [("Half", 200), ("Full", 330), ("Family Pack", 620)]),
        ("Mutton Dum Biryani", "Slow-cooked tender mutton layered with fragrant basmati", 410, False, [("Half", 250), ("Full", 410)]),
        ("Egg Biryani", "Spiced boiled eggs layered with mint and biryani rice", 250, False, None),
        ("Curd Rice", "South Indian tempered yogurt rice with mustard and curry leaves", 170, True, None),
        ("Dal Khichdi", "Comforting lentil and rice pot topped with desi ghee tadka", 220, True, None),
    ],
    "South Indian": [
        ("Plain Dosa", "Crisp golden fermented rice-lentil crepe with chutneys", 110, True, None),
        ("Masala Dosa", "Crisp dosa filled with spiced potato and onion masala", 140, True, None),
        ("Mysore Masala Dosa", "Spicy red-garlic chutney smeared dosa with potato filling", 160, True, None),
        ("Ghee Roast Dosa", "Paper-thin dosa roasted generously with pure cow ghee", 170, True, None),
        ("Rava Dosa", "Crispy netted semolina crepe with pepper and cumin", 150, True, None),
        ("Idli Sambar", "Steamed fluffy rice cakes served with sambar and chutneys", 90, True, [("2 Pcs", 90), ("4 Pcs", 160)]),
        ("Medu Vada", "Crispy golden lentil doughnuts with coconut chutney", 100, True, None),
        ("Onion Uttapam", "Thick savory pancake topped with onions and green chillies", 145, True, None),
        ("Pongal", "Creamy pepper-cumin rice and moong dal with ghee cashews", 130, True, None),
        ("Appam with Stew", "Lacy fermented rice hoppers with mild coconut veg stew", 180, True, None),
    ],
    "Chinese": [
        ("Veg Manchurian", "Crispy veggie dumplings in savory soy-garlic gravy", 220, True, [("Half", 140), ("Full", 220)]),
        ("Chilli Paneer", "Wok-tossed cottage cheese with peppers and green chillies", 260, True, [("Half", 160), ("Full", 260)]),
        ("Veg Hakka Noodles", "Stir-fried noodles with shredded cabbage, carrot and soy", 200, True, None),
        ("Schezwan Noodles", "Fiery Schezwan pepper tossed noodles with veggies", 220, True, None),
        ("Veg Fried Rice", "Wok-tossed basmati rice with spring onions and vegetables", 195, True, None),
        ("Chilli Chicken", "Crispy chicken tossed in spicy soy, garlic and bell peppers", 285, False, [("Half", 175), ("Full", 285)]),
        ("Chicken Fried Rice", "Classic wok-fried rice with egg, chicken and scallions", 240, False, None),
        ("Chicken Hakka Noodles", "Stir-fried noodles with shredded chicken and veggies", 250, False, None),
        ("Veg Spring Rolls", "Crispy golden rolls stuffed with spiced glass noodles", 185, True, None),
        ("Honey Chilli Potato", "Crisp potato fingers glazed in sweet chilli sesame sauce", 195, True, None),
    ],
    "Desserts": [
        ("Gulab Jamun", "Warm khoya dumplings soaked in cardamom rose syrup", 110, True, [("2 Pcs", 110), ("4 Pcs", 200)]),
        ("Rasmalai", "Soft paneer patties chilled in saffron-pistachio milk", 140, True, None),
        ("Gajar Ka Halwa", "Slow-cooked winter carrot pudding with khoya and nuts", 160, True, None),
        ("Kesar Kulfi", "Traditional dense saffron-cardamom Indian ice cream", 120, True, None),
        ("Moong Dal Halwa", "Rich roasted split-moong dessert cooked in pure ghee", 170, True, None),
        ("Chocolate Brownie", "Warm fudgy walnut brownie served with chocolate sauce", 150, True, None),
        ("Brownie with Ice Cream", "Sizzling chocolate brownie topped with vanilla scoop", 210, True, None),
        ("Mango Phirni", "Chilled ground-rice pudding infused with Alphonso mango", 145, True, None),
        ("Rasgulla", "Spongy cottage cheese balls in light sugar syrup", 100, True, None),
        ("Vanilla Ice Cream", "Classic creamy Madagascar vanilla bean double scoop", 95, True, None),
    ],
    "Beverages": [
        ("Masala Chai", "Freshly brewed Assam tea with ginger, cardamom and milk", 45, True, [("Regular", 45), ("Large", 70)]),
        ("Filter Coffee", "Authentic South Indian frothy decoction coffee", 65, True, None),
        ("Cold Coffee", "Chilled blended espresso with milk and vanilla ice cream", 130, True, [("Regular", 130), ("Large", 180)]),
        ("Sweet Lassi", "Churned chilled yogurt drink topped with malai", 95, True, None),
        ("Mango Lassi", "Creamy yogurt smoothie blended with ripe mango pulp", 125, True, None),
        ("Fresh Lime Soda", "Sparkling chilled limeade served sweet, salted or mixed", 85, True, None),
        ("Mint Mojito", "Refreshing crushed mint, lime and soda cooler", 120, True, None),
        ("Buttermilk (Chaas)", "Spiced churned curd with roasted cumin and coriander", 70, True, None),
        ("Badam Milk", "Warm saffron-almond milk garnished with pistachios", 110, True, None),
        ("Mineral Water", "Chilled sealed 1 litre packaged drinking water", 30, True, None),
    ],
}

CUSTOMER_FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Ananya", "Diya", "Saanvi", "Aadhya", "Pari", "Myra",
    "Kavya", "Riya", "Sneha", "Pooja", "Rahul", "Rohan", "Vikram", "Nikhil",
    "Karan", "Siddharth", "Pranav", "Varun", "Meera", "Neha", "Divya", "Shruti",
    "Manish", "Suresh", "Rajesh", "Deepak", "Nandini", "Lakshmi", "Harish", "Gaurav",
]

CUSTOMER_LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Rao", "Gupta",
    "Joshi", "Kulkarni", "Menon", "Bhat", "Desai", "Mehta", "Agarwal", "Singh",
]


def _gen_password(rng, length=12):
    chars = string.ascii_letters + string.digits + "!@#$%"
    return "".join(rng.choice(chars) for _ in range(length))


def _generate_logo_bytes():
    img = Image.new("RGBA", (256, 256), (234, 88, 12, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((24, 24, 232, 232), fill=(255, 247, 237, 255), outline=(124, 45, 18, 255), width=8)
    draw.ellipse((84, 84, 172, 172), fill=(234, 88, 12, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class Command(BaseCommand):
    help = "Wipes the local SQLite database and seeds realistic demo restaurant data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm",
            action="store_true",
            help="Actually back up, wipe, and re-seed the local SQLite database.",
        )

    def _get_delete_targets(self):
        return [
            ("pinelabsapi.PineLabsTransaction", PineLabsTransaction.objects.all()),
            ("pinelabsapi.PineLabsCredential", PineLabsCredential.objects.all()),
            ("inventory.StockTransaction", StockTransaction.objects.all()),
            ("inventory.InventoryItem", InventoryItem.objects.all()),
            ("inventory.Supplier", Supplier.objects.all()),
            ("helpdesk.TicketMedia", TicketMedia.objects.all()),
            ("helpdesk.Ticket", Ticket.objects.all()),
            ("subscriptions.SubscriptionTransaction", SubscriptionTransaction.objects.all()),
            ("userauth.OTPDetails", OTPDetails.objects.all()),
            ("qr.TableQR", TableQR.objects.all()),
            ("qr.OutletTableConfiguration", OutletTableConfiguration.objects.all()),
            ("qr.AdvertisementBanner", AdvertisementBanner.objects.all()),
            ("qr.SpecialMenu", SpecialMenu.objects.all()),
            ("qr.QRCustomization", QRCustomization.objects.all()),
            ("v1.OrderPayment", OrderPayment.objects.all()),
            ("v1.KOT", KOT.objects.all()),
            ("v1.RefundNote", RefundNote.objects.all()),
            ("v1.Customer", Customer.objects.all()),
            ("v1.OrderItem", OrderItem.objects.all()),
            ("v1.Order", Order.objects.all()),
            ("v1.Table", Table.objects.all()),
            ("v1.Menu", Menu.objects.all()),
            ("v1.ProductVariant", ProductVariant.objects.all()),
            ("v1.Product", Product.objects.all()),
            ("v1.Category", Category.objects.all()),
            ("v1.StockRequest", StockRequest.objects.all()),
            ("v1.Coupon", Coupon.objects.all()),
            ("v1.RazorpayCredential", RazorpayCredential.objects.all()),
            ("v1.PrinterConfig", PrinterConfig.objects.all()),
            ("v1.Expense", Expense.objects.all()),
            ("v1.KOTDevice", KOTDevice.objects.all()),
            ("v1.AddOn", AddOn.objects.all()),
            ("v1.OutletAccess", OutletAccess.objects.all()),
            ("v1.EmployeeCredentials", EmployeeCredentials.objects.all()),
            ("v1.Employee", Employee.objects.all()),
            ("v1.PlanAssignment", PlanAssignment.objects.all()),
            ("v1.Outlet", Outlet.objects.all()),
            ("v1.Company", Company.objects.all()),
            ("authtoken.Token", Token.objects.all()),
            ("sessions.Session", Session.objects.all()),
            ("users.CustomUser (non-superuser)", User.objects.filter(is_superuser=False)),
        ]

    def handle(self, *args, **options):
        if not hasattr(Company, "has_pine_labs"):
            raise CommandError("Company.has_pine_labs does not exist. Apply Prompt 1 migrations first.")

        engine = connection.settings_dict.get("ENGINE", "")
        if "sqlite3" not in engine:
            raise CommandError(f"Refusing to run: database engine '{engine}' is not SQLite.")

        db_path = str(connection.settings_dict.get("NAME", ""))
        targets = self._get_delete_targets()

        if not options["confirm"]:
            self.stdout.write(f"Database path: {db_path}")
            self.stdout.write("Dry-run mode (no --confirm passed). Rows that would be deleted:")
            for label, qs in targets:
                self.stdout.write(f"  {label}: {qs.count()}")
            self.stdout.write(
                f"Preserved: v1.Plan ({Plan.objects.count()} rows), superusers ({User.objects.filter(is_superuser=True).count()} rows)"
            )
            return

        # 1. SQLite backup using sqlite3 backup API
        if not os.path.exists(db_path):
            raise CommandError(f"SQLite file not found at {db_path}")

        timestamp = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        backup_path = f"{db_path}.backup-{timestamp}"
        connection.close()

        src_conn = sqlite3.connect(db_path)
        dst_conn = sqlite3.connect(backup_path)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

        # Verify backup opens cleanly
        verify_conn = sqlite3.connect(backup_path)
        try:
            verify_conn.execute("SELECT COUNT(*) FROM sqlite_master;").fetchone()
        finally:
            verify_conn.close()
        self.stdout.write(self.style.SUCCESS(f"Backup verified at: {backup_path}"))

        rng = random.Random(42)

        with transaction.atomic():
            # Clear company on superusers so Company deletion does not cascade to them
            User.objects.filter(is_superuser=True).update(company=None)

            for _, qs in targets:
                qs.delete()

            # Ensure Basic, Pro, Ultra annual plans exist
            ultra_plan = Plan.objects.filter(plan_name="Ultra", price_tenure="annually").first()
            if not ultra_plan:
                ultra_plan = Plan.objects.create(
                    plan_name="Ultra",
                    plan_price=Decimal("20000.00"),
                    price_tenure="annually",
                    permissions={},
                )

            # 1. Company
            company = Company.objects.create(
                name="Mantra Demo Cafe",
                number_of_outlets=1,
                number_of_employees=4,
                address="42, 100 Feet Road, Indiranagar, Bengaluru, Karnataka 560038",
                gst_in="29DEMO0000A1Z5",
                gst_enabled=True,
                has_kot=True,
                has_kot_bill=True,
                has_pine_labs=False,
            )

            # 3. Outlet + generated logo
            outlet = Outlet.objects.create(
                company=company,
                gst_number="29DEMO0000A1Z5",
                outlet_name="Mantra Demo Cafe - Indiranagar",
                address="42, 100 Feet Road, HAL 2nd Stage, Indiranagar, Bengaluru, Karnataka 560038",
                phone_number="08041234567",
                opening_hours="07:00 - 23:00",
                is_active=True,
            )
            outlet.logo.save("mantra_demo_logo.png", ContentFile(_generate_logo_bytes()), save=True)

            # 2. Owner + Store Admin + POS Staff + Waiter
            staff_specs = [
                ("Aarav", "Mehta", "owner@mantrademo.in", "9000000001", "manager"),
                ("Priya", "Nair", "admin@mantrademo.in", "9000000002", "store_admin"),
                ("Rohan", "Sharma", "pos@mantrademo.in", "9000000003", "pos_staff"),
                ("Kiran", "Rao", "waiter@mantrademo.in", "9000000004", "waiter"),
            ]
            created_logins = []
            owner_user = None

            for first_name, last_name, email, phone, role_slug in staff_specs:
                username = f"{first_name}_{last_name}".lower()
                pw = _gen_password(rng)
                u = User.objects.create_user(
                    username=username,
                    email=email,
                    phone_number=phone,
                    company=company,
                    password=pw,
                    first_name=first_name,
                    last_name=last_name,
                    role=role_slug if role_slug != "waiter" else None,
                    verified=True,
                )
                u.plain_password = pw
                u.save()

                emp = Employee.objects.create(
                    company=company,
                    user=u,
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    phone_number=phone,
                    address="Indiranagar, Bengaluru",
                    role=role_slug,
                    is_active=True,
                    permissions={"all": True},
                )
                EmployeeCredentials.objects.create(
                    employee=emp,
                    phone_number=phone,
                    password=pw,
                )
                OutletAccess.objects.create(
                    employee=emp,
                    outlet=outlet,
                    permissions={"all": True},
                )
                created_logins.append((role_slug, username, email, phone, pw))
                if role_slug == "manager":
                    owner_user = u

            today = timezone.localdate()
            PlanAssignment.objects.create(
                user=owner_user,
                plan=ultra_plan,
                valid_till=today + timedelta(days=365),
                status="active",
            )

            # 4. 10 Categories & 100 Products (~20 with variants)
            cat_products = {}
            all_products = []
            products_with_variants = []

            for cat_name, items in CATALOG.items():
                category = Category.objects.create(outlet=outlet, name=cat_name)
                cat_products[cat_name] = []
                for name, desc, price, is_veg, variants in items:
                    prod = Product.objects.create(
                        outlet=outlet,
                        category=category,
                        name=name,
                        description=desc,
                        price=Decimal(str(price)).quantize(Decimal("0.01")),
                        gst_percentage=Decimal("5.00"),
                        is_gst_inclusive=False,
                        is_veg=is_veg,
                        is_stock_out=False,
                    )
                    cat_products[cat_name].append(prod)
                    all_products.append(prod)
                    if variants:
                        v_objs = []
                        for v_name, v_price in variants:
                            v_objs.append(
                                ProductVariant.objects.create(
                                    product=prod,
                                    name=v_name,
                                    price=Decimal(str(v_price)).quantize(Decimal("0.01")),
                                    is_gst_inclusive=False,
                                    extra_description=[],
                                    is_stock_out=False,
                                )
                            )
                        products_with_variants.append((prod, v_objs))

            # 5. 3 Menus
            breakfast_menu = Menu.objects.create(
                outlet=outlet,
                name="Breakfast",
                is_enabled=True,
                open_time=time(7, 0),
                close_time=time(11, 0),
            )
            breakfast_menu.products.set(
                cat_products["South Indian"] + cat_products["Beverages"] + cat_products["Starters"][:3]
            )

            all_day_menu = Menu.objects.create(
                outlet=outlet,
                name="All Day",
                is_enabled=True,
                open_time=time(10, 0),
                close_time=time(23, 0),
            )
            all_day_menu.products.set(all_products)

            dinner_menu = Menu.objects.create(
                outlet=outlet,
                name="Dinner",
                is_enabled=True,
                open_time=time(18, 0),
                close_time=time(23, 0),
            )
            dinner_menu.products.set(
                cat_products["Starters"]
                + cat_products["Soups & Salads"]
                + cat_products["Main Course Veg"]
                + cat_products["Main Course Non-Veg"]
                + cat_products["Breads"]
                + cat_products["Rice & Biryani"]
                + cat_products["Chinese"]
                + cat_products["Desserts"]
            )

            # 6. 3 Special Menus (exactly 5 products each)
            sm1 = SpecialMenu.objects.create(outlet=outlet, name="Chef's Specials")
            sm1.products.set([
                cat_products["Starters"][0],
                cat_products["Main Course Non-Veg"][0],
                cat_products["Main Course Veg"][0],
                cat_products["Rice & Biryani"][5],
                cat_products["Desserts"][0],
            ])
            sm2 = SpecialMenu.objects.create(outlet=outlet, name="Weekend Specials")
            sm2.products.set([
                cat_products["Starters"][5],
                cat_products["Main Course Non-Veg"][3],
                cat_products["Rice & Biryani"][6],
                cat_products["Chinese"][1],
                cat_products["Beverages"][2],
            ])
            sm3 = SpecialMenu.objects.create(outlet=outlet, name="Quick Bites")
            sm3.products.set([
                cat_products["South Indian"][1],
                cat_products["South Indian"][5],
                cat_products["Starters"][3],
                cat_products["Beverages"][0],
                cat_products["Beverages"][1],
            ])

            # 7. QR Setup
            QRCustomization.objects.create(
                outlet=outlet,
                qr_tagline="Fresh Indian Flavours, Served Fast",
                theme_color="#EA580C",
                color_palette=["#EA580C", "#1F2937", "#FFF7ED"],
                is_razorpay_enabled=False,
            )
            OutletTableConfiguration.objects.create(outlet=outlet, number_of_tables=10)

            # 8. 3 Advertisement Banners
            redirect_url = f"https://qr.mantrapos.com/{outlet.id}/"
            for banner_text in ("Weekend+Biryani+Fest", "Flat+15%25+Off+Lunch", "Try+Filter+Coffee"):
                AdvertisementBanner.objects.create(
                    outlet=outlet,
                    image_url=f"https://placehold.co/1200x400?text={banner_text}",
                    redirect_url=redirect_url,
                )

            # 9. 10 Tables (all empty, no current_order)
            tables = []
            for t_num in range(1, 11):
                tables.append(
                    Table.objects.create(
                        outlet=outlet,
                        table_number=t_num,
                        table_id=f"T{t_num}",
                        location="Main Hall",
                        status="empty",
                        current_order=None,
                    )
                )

            # Customer pool of 40 people
            customer_pool = []
            for idx in range(40):
                cname = f"{CUSTOMER_FIRST_NAMES[idx]} {rng.choice(CUSTOMER_LAST_NAMES)}"
                cphone = f"900001{idx + 1:04d}"
                customer_pool.append((cname, cphone))

            # 10. 200 settled orders over the last 30 days
            variant_map = {p.id: vs for p, vs in products_with_variants}
            now = timezone.now()
            kot_counter = 1
            used_order_nums = set()

            for i in range(200):
                while True:
                    order_num = "".join(rng.choices(string.ascii_uppercase + string.digits, k=12))
                    if order_num not in used_order_nums:
                        used_order_nums.add(order_num)
                        break

                is_dine_in = i < 120  # 60% dine-in, 40% takeaway
                table = rng.choice(tables) if is_dine_in else None

                # Lunch (12:00-15:00) or Dinner (19:00-22:30), 0 to 29 days ago, never in future
                days_ago = rng.randint(0, 29)
                base_day = (now - timedelta(days=days_ago)).replace(second=0, microsecond=0)
                if rng.random() < 0.45:
                    hour = rng.randint(12, 14)
                else:
                    hour = rng.randint(19, 22)
                minute = rng.randint(0, 59)
                if hour == 22:
                    minute = rng.randint(0, 30)
                order_dt = base_day.replace(hour=hour, minute=minute)
                if order_dt > now:
                    order_dt = now - timedelta(minutes=rng.randint(30, 180))

                updated_dt = order_dt + timedelta(minutes=rng.randint(20, 60))
                if updated_dt > now:
                    updated_dt = now

                num_items = rng.randint(1, 5)
                chosen_products = [rng.choice(all_products) for _ in range(num_items)]

                order_total = Decimal("0.00")
                order_gst = Decimal("0.00")
                item_specs = []
                kot_items = []

                for prod in chosen_products:
                    qty = rng.randint(1, 3)
                    variants = variant_map.get(prod.id)
                    variant = rng.choice(variants) if variants and rng.random() < 0.6 else None
                    unit_price = variant.price if variant else prod.price
                    gst_pct = prod.gst_percentage or Decimal("0.00")
                    is_incl = variant.is_gst_inclusive if variant else prod.is_gst_inclusive

                    total_item_price = unit_price * qty
                    if is_incl:
                        rate_excl = unit_price / (Decimal("1") + gst_pct / Decimal("100"))
                        gst_amt = total_item_price - (rate_excl * qty)
                        final_price = total_item_price
                    else:
                        gst_amt = (gst_pct / Decimal("100")) * total_item_price
                        final_price = total_item_price + gst_amt

                    gst_amt = gst_amt.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    final_price = final_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                    if order_gst + gst_amt >= Decimal("999.99"):
                        break

                    order_total += final_price
                    order_gst += gst_amt
                    item_specs.append((prod, variant, qty, unit_price, final_price, gst_amt))

                # Guarantee at least 1 item
                if not item_specs:
                    prod = cat_products["Beverages"][0]
                    unit_price = prod.price
                    gst_amt = ((prod.gst_percentage / Decimal("100")) * unit_price).quantize(Decimal("0.01"))
                    final_price = (unit_price + gst_amt).quantize(Decimal("0.01"))
                    order_total = final_price
                    order_gst = gst_amt
                    item_specs.append((prod, None, 1, unit_price, final_price, gst_amt))

                mode = rng.choice(["cash", "upi", "upi", "card"])
                upi_type = rng.choice(["gpay", "phonepe", "paytm"]) if mode == "upi" else None

                order = Order.objects.create(
                    outlet=outlet,
                    order_number=order_num,
                    order_date=order_dt,
                    total_price=order_total,
                    gst=order_gst,
                    status="settled",
                    mode=mode,
                    upi_type=upi_type,
                    payment_status="success",
                    table_number=table,
                )
                Order.objects.filter(id=order.id).update(order_date=order_dt, updated_at=updated_dt)

                for prod, variant, qty, unit_price, final_price, gst_amt in item_specs:
                    oi = OrderItem.objects.create(
                        order=order,
                        product=prod,
                        product_variant=variant,
                        quantity=qty,
                        price=unit_price,
                        total_price=final_price,
                        gst=gst_amt,
                        status="ready",
                    )
                    kot_items.append({
                        "order_item_id": oi.id,
                        "product_name": prod.name,
                        "variant_name": variant.name if variant else None,
                        "quantity": qty,
                        "price": str(unit_price),
                        "gst": str(gst_amt),
                        "total_price": str(final_price),
                        "status": "ready",
                    })

                cname, cphone = rng.choice(customer_pool)
                Customer.objects.create(name=cname, phone_number=cphone, order=order)

                # Create OrderPayment(s) adding up exactly to order.total_price
                if mode != "cash" and rng.random() < 0.15 and order_total > Decimal("50.00"):
                    cash_part = (order_total / Decimal("2")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    other_part = order_total - cash_part
                    p1 = OrderPayment.objects.create(order=order, amount=cash_part, payment_mode="cash")
                    p2 = OrderPayment.objects.create(
                        order=order,
                        amount=other_part,
                        payment_mode=mode,
                        transaction_id=f"TXN{order_num[:8]}",
                    )
                    OrderPayment.objects.filter(id__in=[p1.id, p2.id]).update(created_at=order_dt)
                else:
                    p1 = OrderPayment.objects.create(
                        order=order,
                        amount=order_total,
                        payment_mode=mode,
                        transaction_id=f"TXN{order_num[:8]}" if mode != "cash" else None,
                    )
                    OrderPayment.objects.filter(id=p1.id).update(created_at=order_dt)

                if is_dine_in:
                    kot = KOT.objects.create(
                        table=table,
                        order=order,
                        kot_number=kot_counter,
                        items=kot_items,
                    )
                    KOT.objects.filter(id=kot.id).update(created_at=order_dt)
                    kot_counter += 1

        self.stdout.write(self.style.SUCCESS("Demo data reset and seeded successfully."))
        self.stdout.write("Generated logins:")
        for role_slug, username, email, phone, pw in created_logins:
            self.stdout.write(
                f"  [{role_slug}] username={username} | email={email} | phone={phone} | password={pw}"
            )
