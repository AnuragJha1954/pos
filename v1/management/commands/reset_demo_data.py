import os
import random
import secrets
import sqlite3
import string
from datetime import date, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from django.apps import apps
from django.conf import settings
from django.contrib.admin.models import LogEntry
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
from userauth.plans import ULTRA_FREE_DAYS, get_ultra_free_plan
from userauth.security import get_company_active_plan_assignment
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
from v1.order_status import CLOSED_STATUSES, KITCHEN_STATUSES, mark_paid

User = get_user_model()

PROJECT_APP_LABELS = {
    "v1",
    "qr",
    "subscriptions",
    "counterapi",
    "helpdesk",
    "users",
    "userauth",
    "kot",
    "menu_import",
    "captainapi",
    "inventory",
    "pinelabsapi",
}

PRESERVED_MODELS = {"v1.Plan", "users.CustomUser"}

# Ordered children-before-parents so FK cascades never block deletion
DELETE_MODEL_ORDER = [
    "pinelabsapi.PineLabsTransaction",
    "pinelabsapi.PineLabsCredential",
    "inventory.StockTransaction",
    "inventory.InventoryItem",
    "inventory.Supplier",
    "helpdesk.TicketMedia",
    "helpdesk.Ticket",
    "subscriptions.SubscriptionTransaction",
    "userauth.OTPDetails",
    "qr.TableQR",
    "qr.OutletTableConfiguration",
    "qr.AdvertisementBanner",
    "qr.SpecialMenu",
    "qr.QRCustomization",
    "v1.OrderPayment",
    "v1.KOT",
    "v1.RefundNote",
    "v1.Customer",
    "v1.OrderItem",
    "v1.Order",
    "v1.Table",
    "v1.Menu",
    "v1.ProductVariant",
    "v1.Product",
    "v1.Category",
    "v1.StockRequest",
    "v1.Coupon",
    "v1.RazorpayCredential",
    "v1.PrinterConfig",
    "v1.Expense",
    "v1.KOTDevice",
    "v1.AddOn",
    "v1.OutletAccess",
    "v1.EmployeeCredentials",
    "v1.Employee",
    "v1.PlanAssignment",
    "v1.Outlet",
    "v1.Company",
    "authtoken.Token",
    "sessions.Session",
    "admin.LogEntry",
]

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
    "Pizza & Burgers": [
        ("Margherita Pizza", "Hand-tossed thin crust with San Marzano sauce and mozzarella", 260, True, [("Regular (8\")", 260), ("Medium (11\")", 390)]),
        ("Farmhouse Veg Pizza", "Loaded with bell peppers, sweet corn, olives and mushrooms", 320, True, [("Regular (8\")", 320), ("Medium (11\")", 470)]),
        ("Paneer Makhani Pizza", "Smoky tandoori paneer over spiced makhani sauce", 340, True, None),
        ("Pepperoni Chicken Pizza", "Smoked chicken pepperoni with jalapeños and extra cheese", 380, False, [("Regular (8\")", 380), ("Medium (11\")", 540)]),
        ("BBQ Chicken Pizza", "Char-grilled barbecue chicken with caramelized onions", 370, False, None),
        ("Crispy Veg Burger", "Herb-crusted veggie patty with cheddar and chipotle mayo", 150, True, None),
        ("Paneer Tikka Burger", "Spiced cottage cheese slab with mint mayo in brioche bun", 185, True, [("Single", 185), ("Double Cheese", 235)]),
        ("Classic Chicken Burger", "Crispy fried chicken fillet with lettuce and garlic aioli", 210, False, [("Single", 210), ("Double", 290)]),
        ("Peri Peri Chicken Burger", "Spicy peri peri grilled chicken with pickled onions", 225, False, None),
        ("Loaded Cheese Fries", "Crispy salted fries drizzled with warm cheddar jalapeno sauce", 160, True, None),
    ],
    "Wraps & Sandwiches": [
        ("Paneer Tikka Wrap", "Charred paneer tikka rolled in rumali roti with mint chutney", 180, True, None),
        ("Falafel Hummus Wrap", "Crispy chickpea falafel with creamy hummus and pickled veg", 175, True, None),
        ("Chicken Kathi Roll", "Flaky paratha wrapped around spiced egg and chicken tikka", 220, False, [("Single", 220), ("Double Egg", 250)]),
        ("Seekh Kabab Roll", "Juicy mutton seekh kabab rolled with onions and green chutney", 260, False, None),
        ("Bombay Masala Sandwich", "Grilled three-layer spiced potato, chutney and cheese sandwich", 140, True, None),
        ("Corn & Spinach Toastie", "Creamy sweet corn and spinach stuffed sourdough toastie", 165, True, None),
        ("Pesto Mozzarella Panini", "Pressed ciabatta with basil pesto, tomato and mozzarella", 210, True, None),
        ("Club Veg Sandwich", "Triple-decker toasted sandwich with coleslaw and cheese", 175, True, None),
        ("Chicken Club Sandwich", "Grilled chicken, fried egg, cheddar and crisp lettuce club", 240, False, [("Half", 140), ("Full", 240)]),
        ("Smoked Chicken Panini", "Pressed panini with roast chicken, caramelized onions and mayo", 230, False, None),
    ],
    "Combos & Thalis": [
        ("Executive Veg Thali", "Dal makhani, paneer sabzi, 2 rotis, rice, raita and sweet", 290, True, None),
        ("Maharaja Veg Thali", "Two veg curries, dal, pulao, 2 naans, papad and gulab jamun", 380, True, [("Regular", 380), ("Jain", 380)]),
        ("Executive Non-Veg Thali", "Butter chicken, dal tadka, 2 rotis, jeera rice and dessert", 360, False, None),
        ("South Indian Tiffin Combo", "Mini masala dosa, 2 idlis, 1 medu vada and filter coffee", 210, True, None),
        ("Chole Bhature Platter", "2 fluffy bhaturas with Amritsari chole, pickle and lassi", 220, True, None),
        ("Rajma Chawal Bowl", "Homestyle Jammu rajma over steamed basmati rice with kachumber", 190, True, [("Regular", 190), ("Large", 250)]),
        ("Dal Makhani & Naan Combo", "Creamy dal makhani paired with 2 butter naans and onion salad", 240, True, None),
        ("Chinese Veg Bowl", "Veg fried rice or hakka noodles with veg manchurian gravy", 250, True, None),
        ("Chinese Chicken Bowl", "Chicken fried rice paired with spicy chilli chicken gravy", 295, False, None),
        ("Burger Fries & Coke Combo", "Crispy veg burger, salted fries and chilled soft drink", 230, True, [("Veg", 230), ("Chicken", 270)]),
    ],
}

CUSTOMER_FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Ananya", "Diya", "Saanvi", "Aadhya", "Pari", "Myra",
    "Kavya", "Riya", "Sneha", "Pooja", "Rahul", "Rohan", "Vikram", "Nikhil",
    "Karan", "Siddharth", "Pranav", "Varun", "Meera", "Neha", "Divya", "Shruti",
    "Manish", "Suresh", "Rajesh", "Deepak", "Nandini", "Lakshmi", "Harish", "Gaurav",
    "Tanvi", "Kriti", "Abhishek", "Nitin", "Swati", "Pallavi", "Mayank", "Tarun",
    "Yash", "Akash", "Shreya", "Anjali", "Komal", "Dev", "Rishi", "Simran",
    "Mohit", "Preeti", "Chaitanya", "Gautam",
]

CUSTOMER_LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Rao", "Gupta",
    "Joshi", "Kulkarni", "Menon", "Bhat", "Desai", "Mehta", "Agarwal", "Singh",
]

CATEGORY_PALETTE = [
    (234, 88, 12), (22, 163, 74), (202, 138, 4), (185, 28, 28),
    (180, 83, 9), (217, 119, 6), (13, 148, 136), (220, 38, 38),
    (219, 39, 119), (37, 99, 235), (124, 58, 237), (5, 150, 105),
    (147, 51, 234),
]


def _gen_password(length=12):
    alphabet = string.ascii_letters + string.digits + "!@#$%"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def _make_png_bytes(bg_rgb, accent_rgb=(255, 247, 237), size=(256, 256)):
    img = Image.new("RGBA", size, (*bg_rgb, 255))
    draw = ImageDraw.Draw(img)
    w, h = size
    draw.ellipse((w // 8, h // 8, w - w // 8, h - h // 8), fill=(*accent_rgb, 255), outline=(40, 40, 40, 255), width=6)
    draw.ellipse((w // 3, h // 3, w - w // 3, h - h // 3), fill=(*bg_rgb, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _calc_item_totals(unit_price, qty, gst_pct, is_incl, gst_enabled=True):
    total_item_price = unit_price * qty
    if not gst_enabled or gst_pct == Decimal("0.00"):
        return Decimal("0.00"), total_item_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if is_incl:
        rate_excl = unit_price / (Decimal("1") + gst_pct / Decimal("100"))
        gst_amt = total_item_price - (rate_excl * qty)
        final_price = total_item_price
    else:
        gst_amt = (gst_pct / Decimal("100")) * total_item_price
        final_price = total_item_price + gst_amt
    return (
        gst_amt.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        final_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
    )


class Command(BaseCommand):
    help = "Wipes the local SQLite database and seeds one complete demo restaurant."

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm",
            action="store_true",
            help="Actually back up, wipe, and re-seed the local SQLite database.",
        )
        parser.add_argument(
            "--no-live-orders",
            action="store_true",
            help="Skip creating the 12 live orders and leave all tables empty.",
        )

    def _collect_delete_targets(self):
        model_map = {}
        for m in apps.get_models():
            label = f"{m._meta.app_label}.{m.__name__}"
            if m._meta.app_label in PROJECT_APP_LABELS or label in ("authtoken.Token", "sessions.Session", "admin.LogEntry"):
                model_map[label] = m

        known = set(DELETE_MODEL_ORDER) | PRESERVED_MODELS
        unhandled = sorted(set(model_map.keys()) - known)
        if unhandled:
            raise CommandError(
                f"Unhandled project model(s) found: {', '.join(unhandled)}. "
                "Add them to DELETE_MODEL_ORDER or PRESERVED_MODELS in reset_demo_data.py."
            )

        targets = []
        for label in DELETE_MODEL_ORDER:
            model = model_map.get(label)
            if model is not None:
                targets.append((label, model, model.objects.all()))
        targets.append(("users.CustomUser (non-superuser)", User, User.objects.filter(is_superuser=False)))
        return targets

    def _reset_sqlite_sequences(self, targets):
        table_names = []
        for label, model, _ in targets:
            if label.startswith("users.CustomUser") and User.objects.filter(is_superuser=True).exists():
                continue
            table_names.append(model._meta.db_table)

        if not table_names:
            return

        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence';")
            if cursor.fetchone():
                placeholders = ", ".join(["%s"] * len(table_names))
                cursor.execute(f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders});", table_names)

    def _ensure_plans(self):
        ultra_free = get_ultra_free_plan()
        for name, price in (("Basic", "10000.00"), ("Pro", "15000.00"), ("Ultra", "20000.00")):
            plan = Plan.objects.filter(plan_name=name, price_tenure="annually").order_by("id").first()
            if plan:
                if plan.plan_price != Decimal(price):
                    plan.plan_price = Decimal(price)
                    plan.save(update_fields=["plan_price"])
            else:
                Plan.objects.create(
                    plan_name=name,
                    plan_price=Decimal(price),
                    price_tenure="annually",
                    permissions={},
                )
        return ultra_free

    def handle(self, *args, **options):
        if not hasattr(Company, "has_pine_labs"):
            raise CommandError("Company.has_pine_labs does not exist. Apply migrations first.")

        if not settings.DEBUG:
            raise CommandError("Refusing to run: settings.DEBUG is False (local development only).")

        engine = connection.settings_dict.get("ENGINE", "")
        if "sqlite3" not in engine:
            raise CommandError(f"Refusing to run: database engine '{engine}' is not SQLite.")

        db_path = str(connection.settings_dict.get("NAME", ""))
        targets = self._collect_delete_targets()

        if not options["confirm"]:
            self.stdout.write(f"Database path: {db_path}")
            self.stdout.write("Dry-run mode (no --confirm passed). Rows that would be deleted:")
            for label, _, qs in targets:
                self.stdout.write(f"  {label}: {qs.count()}")
            self.stdout.write(
                f"Preserved: v1.Plan ({Plan.objects.count()} rows), superusers ({User.objects.filter(is_superuser=True).count()} rows)"
            )
            return

        # Verify & backup SQLite DB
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

        verify_conn = sqlite3.connect(backup_path)
        try:
            verify_conn.execute("SELECT COUNT(*) FROM sqlite_master;").fetchone()
        finally:
            verify_conn.close()
        self.stdout.write(self.style.SUCCESS(f"Backup verified at: {backup_path}"))

        summary = self.seed_database(
            targets=targets,
            no_live_orders=options["no_live_orders"],
            backup_path=backup_path,
        )

        self.stdout.write(self.style.SUCCESS("Demo data reset and seeded successfully."))
        self.stdout.write(f"Backup path: {backup_path}")
        self.stdout.write(f"Company ID: {summary['company_id']} | Outlet ID: {summary['outlet_id']} | Plan expires: {summary['plan_valid_till']}")
        self.stdout.write("Row counts:")
        for label, count in summary["row_counts"]:
            self.stdout.write(f"  {label}: {count}")
        self.stdout.write("Orders by status:")
        for st, cnt in summary["orders_by_status"].items():
            self.stdout.write(f"  {st}: {cnt}")
        self.stdout.write("Generated logins (printed once, not saved to any file):")
        for role_slug, email, phone, pw, is_active in summary["logins"]:
            status_note = "" if is_active else " [DEACTIVATED]"
            self.stdout.write(f"  [{role_slug}]{status_note} email={email} | phone={phone} | password={pw}")

    def seed_database(self, targets=None, no_live_orders=False, backup_path=""):
        if targets is None:
            targets = self._collect_delete_targets()

        rng = random.Random(42)
        now = timezone.localtime()
        today = now.date()

        with transaction.atomic():
            User.objects.filter(is_superuser=True).update(company=None)

            for _, _, qs in targets:
                qs.delete()

            if "sqlite3" in connection.settings_dict.get("ENGINE", ""):
                self._reset_sqlite_sequences(targets)

            ultra_free = self._ensure_plans()

            # 1. Company
            company = Company.objects.create(
                name="Mantra Demo Cafe",
                number_of_outlets=1,
                number_of_employees=10,
                address="42, 100 Feet Road, Indiranagar, Bengaluru, Karnataka 560038",
                gst_in="29DEMO0000A1Z5",
                gst_enabled=True,
                has_kot=True,
                has_kot_bill=True,
                has_pine_labs=False,
            )

            # 2. Outlet (all fields filled)
            outlet = Outlet.objects.create(
                company=company,
                gst_number="29DEMO0000A1Z5",
                outlet_name="Mantra Demo Cafe - Indiranagar",
                address="42, 100 Feet Road, HAL 2nd Stage, Indiranagar, Bengaluru, Karnataka 560038",
                phone_number="08041234567",
                opening_hours="07:00 - 23:00",
                is_active=True,
                bank_account_number="50200012345678",
                ifsc_code="HDFC0000123",
            )
            logo_bytes = _make_png_bytes((234, 88, 12))
            outlet.logo.save("mantra_demo_logo.png", ContentFile(logo_bytes), save=True)

            # 3. Employees (10): 1 manager, 2 store_admin, 4 pos_staff (1 deactivated), 3 waiter
            staff_specs = [
                ("Aarav", "Mehta", "owner@mantrademo.in", "9000000001", "manager", True, date(1988, 4, 14)),
                ("Priya", "Nair", "admin1@mantrademo.in", "9000000002", "store_admin", True, date(1991, 8, 22)),
                ("Vikram", "Desai", "admin2@mantrademo.in", "9000000003", "store_admin", True, date(1990, 11, 5)),
                ("Rohan", "Sharma", "pos1@mantrademo.in", "9000000004", "pos_staff", True, date(1995, 1, 19)),
                ("Sneha", "Patel", "pos2@mantrademo.in", "9000000005", "pos_staff", True, date(1996, 6, 30)),
                ("Nikhil", "Verma", "pos3@mantrademo.in", "9000000006", "pos_staff", True, date(1994, 9, 12)),
                ("Karan", "Gupta", "pos4@mantrademo.in", "9000000007", "pos_staff", False, date(1997, 3, 8)),
                ("Kiran", "Rao", "waiter1@mantrademo.in", "9000000008", "waiter", True, date(1998, 5, 25)),
                ("Ananya", "Iyer", "waiter2@mantrademo.in", "9000000009", "waiter", True, date(1999, 7, 17)),
                ("Arjun", "Menon", "waiter3@mantrademo.in", "9000000010", "waiter", True, date(1998, 12, 3)),
            ]
            created_logins = []
            employees = []
            owner_user = None

            for idx, (fname, lname, email, phone, role_slug, is_active, dob) in enumerate(staff_specs, start=1):
                username = f"{fname}_{lname}".lower()
                pw = _gen_password()
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    phone_number=phone,
                    company=company,
                    password=pw,
                    first_name=fname,
                    last_name=lname,
                    role=role_slug if role_slug != "waiter" else None,
                    verified=True,
                    is_active=True,
                )
                user.plain_password = pw
                user.save(update_fields=["plain_password"])

                emp = Employee.objects.create(
                    company=company,
                    user=user,
                    first_name=fname,
                    last_name=lname,
                    email=email,
                    phone_number=phone,
                    address=f"{10 + idx}, CMH Road, Indiranagar, Bengaluru",
                    date_of_birth=dob,
                    role=role_slug,
                    is_active=is_active,
                    employee_code=f"EMP{idx:03d}",
                    permissions={"all": True} if role_slug in ("manager", "store_admin") else {"pos": True},
                )
                avatar_bytes = _make_png_bytes((59 + idx * 15, 130, 200), size=(128, 128))
                emp.profile_image.save(f"emp_{idx:03d}.png", ContentFile(avatar_bytes), save=True)

                EmployeeCredentials.objects.create(
                    employee=emp,
                    email=email,
                    phone_number=phone,
                    password=pw,
                )
                OutletAccess.objects.create(
                    employee=emp,
                    outlet=outlet,
                    permissions={"all": True} if role_slug in ("manager", "store_admin") else {"pos": True},
                )
                employees.append(emp)
                created_logins.append((role_slug, email, phone, pw, is_active))
                if role_slug == "manager":
                    owner_user = user

            # Assign Ultra Free plan ONLY
            plan_valid_till = today + timedelta(days=ULTRA_FREE_DAYS)
            PlanAssignment.objects.create(
                user=owner_user,
                plan=ultra_free,
                valid_till=plan_valid_till,
                status="active",
            )

            # 4. 13 Categories & 130 Products
            cat_products = {}
            all_products = []
            products_with_variants = []
            all_variants = []

            for cat_idx, (cat_name, items) in enumerate(CATALOG.items()):
                category = Category.objects.create(outlet=outlet, name=cat_name)
                cat_products[cat_name] = []
                cat_img_bytes = _make_png_bytes(CATEGORY_PALETTE[cat_idx % len(CATEGORY_PALETTE)], size=(200, 200))
                shared_image_name = None

                for item_idx, (name, desc, price, is_veg, variants) in enumerate(items):
                    # GST variety: mostly 5%, some 12% & 18%, 2 with 0%, ~10 inclusive
                    gst_pct = Decimal("5.00")
                    if cat_name == "Beverages" and item_idx in (9, 8):
                        gst_pct = Decimal("0.00")
                    elif cat_name in ("Pizza & Burgers", "Desserts") and item_idx in (0, 1, 5, 6):
                        gst_pct = Decimal("12.00")
                    elif cat_name == "Combos & Thalis" and item_idx in (1, 2):
                        gst_pct = Decimal("18.00")

                    is_incl = (cat_idx in (0, 4, 6, 9, 10) and item_idx in (0, 3))

                    prod = Product.objects.create(
                        outlet=outlet,
                        category=category,
                        name=name,
                        description=desc,
                        price=Decimal(str(price)).quantize(Decimal("0.01")),
                        gst_percentage=gst_pct,
                        is_gst_inclusive=is_incl,
                        is_veg=is_veg,
                        is_stock_out=False,
                    )
                    if shared_image_name is None:
                        prod.image.save(f"cat_{cat_idx + 1}.png", ContentFile(cat_img_bytes), save=True)
                        shared_image_name = prod.image.name
                    else:
                        prod.image.name = shared_image_name
                        prod.save(update_fields=["image"])

                    cat_products[cat_name].append(prod)
                    all_products.append(prod)
                    if variants:
                        v_objs = []
                        for v_name, v_price in variants:
                            v = ProductVariant.objects.create(
                                product=prod,
                                name=v_name,
                                price=Decimal(str(v_price)).quantize(Decimal("0.01")),
                                is_gst_inclusive=is_incl,
                                extra_description=[],
                                is_stock_out=False,
                            )
                            v_objs.append(v)
                            all_variants.append(v)
                        products_with_variants.append((prod, v_objs))

            # Mark 5 products and 3 variants out of stock
            stockout_products = [
                cat_products["Starters"][6],
                cat_products["Main Course Non-Veg"][7],
                cat_products["Desserts"][4],
                cat_products["Pizza & Burgers"][4],
                cat_products["Combos & Thalis"][3],
            ]
            for sp in stockout_products:
                sp.is_stock_out = True
                sp.save(update_fields=["is_stock_out"])

            for sv in all_variants[:3]:
                sv.is_stock_out = True
                sv.save(update_fields=["is_stock_out"])

            # 5. 3 Menus
            breakfast_menu = Menu.objects.create(
                outlet=outlet, name="Breakfast", is_enabled=True, open_time=time(7, 0), close_time=time(11, 0)
            )
            breakfast_menu.products.set(
                cat_products["South Indian"] + cat_products["Beverages"] + cat_products["Starters"][:3]
            )

            all_day_menu = Menu.objects.create(
                outlet=outlet, name="All Day", is_enabled=True, open_time=time(10, 0), close_time=time(23, 0)
            )
            all_day_menu.products.set(all_products)

            dinner_menu = Menu.objects.create(
                outlet=outlet, name="Dinner", is_enabled=True, open_time=time(18, 0), close_time=time(23, 0)
            )
            dinner_menu.products.set(
                cat_products["Starters"]
                + cat_products["Soups & Salads"]
                + cat_products["Main Course Veg"]
                + cat_products["Main Course Non-Veg"]
                + cat_products["Breads"]
                + cat_products["Rice & Biryani"]
                + cat_products["Chinese"]
                + cat_products["Pizza & Burgers"]
                + cat_products["Combos & Thalis"]
                + cat_products["Desserts"]
            )

            # 6. 3 Special Menus (5 products each)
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
                cat_products["Pizza & Burgers"][2],
                cat_products["Beverages"][2],
            ])
            sm3 = SpecialMenu.objects.create(outlet=outlet, name="Quick Bites")
            sm3.products.set([
                cat_products["South Indian"][1],
                cat_products["Wraps & Sandwiches"][0],
                cat_products["Starters"][3],
                cat_products["Beverages"][0],
                cat_products["Beverages"][1],
            ])

            # 7. QR Setup (15 tables) + 3 Banners
            qr_custom = QRCustomization.objects.create(
                outlet=outlet,
                qr_tagline="Fresh Indian Flavours, Served Fast",
                theme_color="#EA580C",
                color_palette=["#EA580C", "#1F2937", "#FFF7ED"],
                is_razorpay_enabled=False,
            )
            qr_custom.qr_logo.save("qr_logo.png", ContentFile(logo_bytes), save=True)
            OutletTableConfiguration.objects.create(outlet=outlet, number_of_tables=15)

            redirect_url = f"https://qr.mantrapos.com/{outlet.id}/"
            for banner_text in ("Weekend+Biryani+Fest", "Flat+15%25+Off+Lunch", "Try+Filter+Coffee"):
                AdvertisementBanner.objects.create(
                    outlet=outlet,
                    image_url=f"https://placehold.co/1200x400?text={banner_text}",
                    redirect_url=redirect_url,
                )

            # 8. 15 Tables (8 Main Hall, 4 Terrace, 3 Family Room)
            tables = []
            for t_num in range(1, 16):
                if t_num <= 8:
                    loc = "Main Hall"
                elif t_num <= 12:
                    loc = "Terrace"
                else:
                    loc = "Family Room"
                tables.append(
                    Table.objects.create(
                        outlet=outlet,
                        table_number=t_num,
                        table_id=f"T{t_num}",
                        location=loc,
                        status="empty",
                        current_order=None,
                    )
                )

            # 9. 6 Coupons
            c1 = Coupon.objects.create(
                outlet=outlet,
                coupon_code="DEMO20",
                discount_type="percentage",
                discount_value=Decimal("20.00"),
                max_discount_amount=Decimal("150.00"),
                min_cart_value=Decimal("300.00"),
                expiry_date=now + timedelta(days=60),
                is_active=True,
            )
            c2 = Coupon.objects.create(
                outlet=outlet,
                coupon_code="FLAT100",
                discount_type="rupees",
                discount_value=Decimal("100.00"),
                min_cart_value=Decimal("400.00"),
                expiry_date=now + timedelta(days=60),
                is_active=True,
            )
            c3 = Coupon.objects.create(
                outlet=outlet,
                coupon_code="BIRYANI50",
                discount_type="rupees",
                discount_value=Decimal("50.00"),
                min_cart_value=Decimal("200.00"),
                expiry_date=now + timedelta(days=45),
                is_active=True,
            )
            c3.products.set(cat_products["Rice & Biryani"][3:7])

            c4 = Coupon.objects.create(
                outlet=outlet,
                coupon_code="PIZZA15",
                discount_type="percentage",
                discount_value=Decimal("15.00"),
                max_discount_amount=Decimal("120.00"),
                min_cart_value=Decimal("250.00"),
                expiry_date=now + timedelta(days=45),
                is_active=True,
            )
            c4.categories.add(Category.objects.get(outlet=outlet, name="Pizza & Burgers"))

            Coupon.objects.create(
                outlet=outlet,
                coupon_code="EXPIRED10",
                discount_type="percentage",
                discount_value=Decimal("10.00"),
                expiry_date=now - timedelta(days=10),
                is_active=True,
            )
            Coupon.objects.create(
                outlet=outlet,
                coupon_code="INACTIVE50",
                discount_type="rupees",
                discount_value=Decimal("50.00"),
                expiry_date=now + timedelta(days=30),
                is_active=False,
            )

            # 10. 60 Customers (20 frequent, 40 occasional)
            customer_pool = [
                (f"{CUSTOMER_FIRST_NAMES[idx]} {rng.choice(CUSTOMER_LAST_NAMES)}", f"900001{idx + 1:04d}")
                for idx in range(60)
            ]
            frequent_customers = customer_pool[:20]

            # 11. 270 Finished Orders over last 90 days
            variant_map = {p.id: vs for p, vs in products_with_variants}
            kot_counter = 1
            used_order_nums = set()

            def _next_order_num():
                while True:
                    num = "".join(rng.choices(string.ascii_uppercase + string.digits, k=12))
                    if num not in used_order_nums:
                        used_order_nums.add(num)
                        return num

            # Build 270 timestamps over last 90 days with guaranteed recent counts
            finished_dates = []
            # Yesterday: at least 8
            for _ in range(10):
                finished_dates.append(today - timedelta(days=1))
            # Today earlier if time allows
            today_count = min(5, max(0, now.hour - 8))
            for _ in range(today_count):
                finished_dates.append(today)
            # Last 2..6 days: at least 22 more -> >= 30 in last 7 days
            for _ in range(25):
                finished_dates.append(today - timedelta(days=rng.randint(2, 6)))
            # Last 7..29 days: at least 60 more -> >= 90 in last 30 days
            for _ in range(65):
                finished_dates.append(today - timedelta(days=rng.randint(7, 29)))
            # Remaining up to 270 across 30..89 days (weekend bias)
            while len(finished_dates) < 270:
                d_off = rng.randint(30, 89)
                cand = today - timedelta(days=d_off)
                if cand.weekday() in (4, 5, 6) or rng.random() < 0.6:
                    finished_dates.append(cand)

            rng.shuffle(finished_dates)

            finished_statuses = (
                ["settled"] * 250
                + ["cancelled"] * 10
                + ["refunded"] * 8
                + ["rejected"] * 2
            )
            rng.shuffle(finished_statuses)

            notes_pool = [
                "Less spicy please",
                "No onion no garlic",
                "Extra crispy",
                "Pack chutney separately",
                "Birthday table",
                "Allergy: no peanuts",
            ]

            for idx in range(270):
                order_status = finished_statuses[idx]
                base_date = finished_dates[idx]

                # Lunch (12-15) or Dinner (19-22:30)
                if base_date == today:
                    max_h = max(8, now.hour - 1)
                    hour = rng.randint(8, max_h)
                    minute = rng.randint(0, 50)
                else:
                    hour = rng.randint(12, 14) if rng.random() < 0.45 else rng.randint(19, 22)
                    minute = rng.randint(0, 30) if hour == 22 else rng.randint(0, 59)

                order_dt = timezone.make_aware(
                    timezone.datetime(base_date.year, base_date.month, base_date.day, hour, minute),
                    timezone.get_current_timezone(),
                )
                if order_dt > now - timedelta(minutes=50):
                    order_dt = now - timedelta(minutes=rng.randint(55, 180))

                updated_dt = min(now, order_dt + timedelta(minutes=rng.randint(20, 55)))

                # Channel mix: 55% dine-in, 25% takeaway, 20% QR
                r_chan = rng.random()
                if r_chan < 0.55:
                    channel = "dine_in"
                    table = rng.choice(tables)
                elif r_chan < 0.80:
                    channel = "takeaway"
                    table = None
                else:
                    channel = "qr"
                    table = rng.choice(tables) if rng.random() < 0.7 else None

                num_items = rng.randint(1, 6)
                chosen = [rng.choice(all_products) for _ in range(num_items)]
                order_total = Decimal("0.00")
                order_gst = Decimal("0.00")
                item_specs = []
                kot_items = []

                for prod in chosen:
                    qty = rng.randint(1, 3)
                    variants = variant_map.get(prod.id)
                    variant = rng.choice(variants) if variants and rng.random() < 0.55 else None
                    unit_price = variant.price if variant else prod.price
                    gst_pct = prod.gst_percentage or Decimal("0.00")
                    is_incl = variant.is_gst_inclusive if variant else prod.is_gst_inclusive
                    gst_amt, final_price = _calc_item_totals(unit_price, qty, gst_pct, is_incl, gst_enabled=True)

                    if order_gst + gst_amt >= Decimal("999.99"):
                        break
                    order_total += final_price
                    order_gst += gst_amt
                    item_specs.append((prod, variant, qty, unit_price, final_price, gst_amt))

                if not item_specs:
                    prod = cat_products["Beverages"][0]
                    gst_amt, final_price = _calc_item_totals(prod.price, 1, prod.gst_percentage, prod.is_gst_inclusive)
                    order_total = final_price
                    order_gst = gst_amt
                    item_specs.append((prod, None, 1, prod.price, final_price, gst_amt))

                mode = rng.choice(["cash", "upi", "upi", "card"])
                upi_type = rng.choice(["gpay", "phonepe", "paytm"]) if mode == "upi" else None
                if order_status in ("settled", "refunded"):
                    pay_status = "success"
                elif order_status == "cancelled":
                    pay_status = "cancelled"
                else:
                    pay_status = "failed"

                order_num = _next_order_num()
                order = Order.objects.create(
                    outlet=outlet,
                    order_number=order_num,
                    order_date=order_dt,
                    total_price=order_total,
                    gst=order_gst,
                    status=order_status,
                    mode=mode if order_status in ("settled", "refunded") else None,
                    upi_type=upi_type if order_status in ("settled", "refunded") else None,
                    payment_status=pay_status,
                    table_number=table,
                    note=rng.choice(notes_pool) if rng.random() < 0.2 else None,
                    needs_kitchen=False,
                )
                Order.objects.filter(id=order.id).update(order_date=order_dt, updated_at=updated_dt)

                item_st = "rejected" if order_status == "rejected" else "ready_to_serve"
                for prod, variant, qty, unit_price, final_price, gst_amt in item_specs:
                    oi = OrderItem.objects.create(
                        order=order,
                        product=prod,
                        product_variant=variant,
                        quantity=qty,
                        price=unit_price,
                        total_price=final_price,
                        gst=gst_amt,
                        status=item_st,
                    )
                    kot_items.append({
                        "order_item_id": oi.id,
                        "product_name": prod.name,
                        "variant_name": variant.name if variant else None,
                        "quantity": qty,
                        "price": str(unit_price),
                        "gst": str(gst_amt),
                        "total_price": str(final_price),
                        "status": item_st,
                    })

                cname, cphone = rng.choice(frequent_customers) if rng.random() < 0.6 else rng.choice(customer_pool)
                Customer.objects.create(name=cname, phone_number=cphone, order=order)

                if order_status in ("settled", "refunded"):
                    # About 15 settled orders with a coupon part
                    use_coupon = (order_status == "settled" and idx < 25 and order_total > Decimal("150.00"))
                    if use_coupon:
                        coupon_part = min(Decimal("50.00"), (order_total * Decimal("0.15")).quantize(Decimal("0.01")))
                        rem_part = order_total - coupon_part
                        p1 = OrderPayment.objects.create(order=order, amount=coupon_part, payment_mode="coupon")
                        p2 = OrderPayment.objects.create(
                            order=order,
                            amount=rem_part,
                            payment_mode=mode,
                            transaction_id=f"TXN{order_num[:8]}" if mode != "cash" else None,
                        )
                        OrderPayment.objects.filter(id__in=[p1.id, p2.id]).update(created_at=order_dt)
                    elif mode != "cash" and rng.random() < 0.15 and order_total > Decimal("50.00"):
                        cash_part = (order_total / Decimal("2")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                        other_part = order_total - cash_part
                        p1 = OrderPayment.objects.create(order=order, amount=cash_part, payment_mode="cash")
                        p2 = OrderPayment.objects.create(
                            order=order, amount=other_part, payment_mode=mode, transaction_id=f"TXN{order_num[:8]}"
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

                if order_status == "refunded":
                    rn = RefundNote.objects.create(
                        order=order,
                        refund_title="Customer Refund",
                        refund_description="Item quality / order cancellation refund processed at counter.",
                        refund_amount=order_total,
                    )
                    RefundNote.objects.filter(id=rn.id).update(created_at=updated_dt)

                if channel in ("dine_in", "qr") and order_status != "rejected":
                    kot_table = table if table else tables[0]
                    kot = KOT.objects.create(table=kot_table, order=order, kot_number=kot_counter, items=kot_items)
                    KOT.objects.filter(id=kot.id).update(created_at=order_dt)
                    kot_counter += 1

            # 12. Live Orders (12 within last 45 mins) unless --no-live-orders
            if not no_live_orders:
                def _create_live_order(
                    *,
                    status,
                    table=None,
                    link_table_status=None,
                    payment_status="not_required",
                    mode=None,
                    needs_kitchen=False,
                    item_statuses=("pending", "pending"),
                    create_kot=True,
                    paid_amount=False,
                    mins_ago=15,
                ):
                    nonlocal kot_counter
                    order_dt = now - timedelta(minutes=mins_ago)
                    prods = [rng.choice(all_products) for _ in item_statuses]
                    o_total = Decimal("0.00")
                    o_gst = Decimal("0.00")
                    specs = []
                    for p, ist in zip(prods, item_statuses):
                        gst_amt, final_price = _calc_item_totals(p.price, 1, p.gst_percentage, p.is_gst_inclusive)
                        o_total += final_price
                        o_gst += gst_amt
                        specs.append((p, ist, final_price, gst_amt))

                    onum = _next_order_num()
                    ord_obj = Order.objects.create(
                        outlet=outlet,
                        order_number=onum,
                        order_date=order_dt,
                        total_price=o_total,
                        gst=o_gst,
                        status=status,
                        mode=mode,
                        payment_status=payment_status,
                        table_number=table,
                        needs_kitchen=needs_kitchen,
                    )
                    Order.objects.filter(id=ord_obj.id).update(order_date=order_dt, updated_at=order_dt)

                    k_items = []
                    for p, ist, final_price, gst_amt in specs:
                        oi = OrderItem.objects.create(
                            order=ord_obj,
                            product=p,
                            quantity=1,
                            price=p.price,
                            total_price=final_price,
                            gst=gst_amt,
                            status=ist,
                        )
                        k_items.append({
                            "order_item_id": oi.id,
                            "product_name": p.name,
                            "variant_name": None,
                            "quantity": 1,
                            "price": str(p.price),
                            "gst": str(gst_amt),
                            "total_price": str(final_price),
                            "status": ist,
                        })

                    cname, cphone = rng.choice(frequent_customers)
                    Customer.objects.create(name=cname, phone_number=cphone, order=ord_obj)

                    if paid_amount:
                        pm = OrderPayment.objects.create(
                            order=ord_obj,
                            amount=o_total,
                            payment_mode=mode or "cash",
                            transaction_id=f"TXN{onum[:8]}" if mode in ("upi", "card") else None,
                        )
                        OrderPayment.objects.filter(id=pm.id).update(created_at=order_dt)

                    if create_kot:
                        kt = table if table else tables[0]
                        kot = KOT.objects.create(table=kt, order=ord_obj, kot_number=kot_counter, items=k_items)
                        KOT.objects.filter(id=kot.id).update(created_at=order_dt)
                        kot_counter += 1

                    if table and link_table_status:
                        table.status = link_table_status
                        table.current_order = ord_obj
                        table.save(update_fields=["status", "current_order"])

                # 2 dine-in pending (running_kot, linked)
                _create_live_order(status="pending", table=tables[0], link_table_status="running_kot", item_statuses=("pending", "pending"), mins_ago=12)
                _create_live_order(status="pending", table=tables[1], link_table_status="running_kot", item_statuses=("pending", "pending"), mins_ago=18)

                # 2 dine-in processing, items partly ready (running_kot, linked)
                _create_live_order(status="processing", table=tables[2], link_table_status="running_kot", item_statuses=("ready_to_serve", "processing"), mins_ago=22)
                _create_live_order(status="processing", table=tables[3], link_table_status="running_kot", item_statuses=("ready_to_serve", "processing"), mins_ago=25)

                # 1 dine-in ready (running, linked)
                _create_live_order(status="ready", table=tables[4], link_table_status="running", item_statuses=("ready_to_serve", "ready_to_serve"), mins_ago=30)

                # 1 dine-in completed, not paid (running, linked)
                _create_live_order(status="completed", table=tables[5], link_table_status="running", item_statuses=("ready_to_serve", "ready_to_serve"), mins_ago=35)

                # 1 dine-in payment_pending (running, linked)
                _create_live_order(status="payment_pending", table=tables[6], link_table_status="running", payment_status="pending", mode="card", item_statuses=("ready_to_serve",), mins_ago=40)

                # 2 QR table orders pending (table_number set, NOT table.current_order)
                _create_live_order(status="pending", table=tables[8], link_table_status=None, payment_status="success", mode="upi", item_statuses=("pending", "pending"), paid_amount=True, mins_ago=10)
                _create_live_order(status="pending", table=tables[9], link_table_status=None, payment_status="success", mode="upi", item_statuses=("pending",), paid_amount=True, mins_ago=14)

                # 2 paid takeaways confirmed, needs_kitchen=True, no table
                _create_live_order(status="confirmed", table=None, payment_status="success", mode="cash", needs_kitchen=True, item_statuses=("pending", "pending"), paid_amount=True, mins_ago=8)
                _create_live_order(status="confirmed", table=None, payment_status="success", mode="upi", needs_kitchen=True, item_statuses=("pending",), paid_amount=True, mins_ago=16)

                # 1 draft order
                _create_live_order(status="draft", table=None, payment_status="not_required", item_statuses=("draft", "draft"), create_kot=False, mins_ago=5)

                # 1 more table is 'paid' with no current order
                tables[7].status = "paid"
                tables[7].current_order = None
                tables[7].save(update_fields=["status", "current_order"])

            # 13. Kitchen & stock: 8 StockRequests, PrinterConfig (2 printers), 1 KOTDevice (not logged in)
            sr_specs = ["PENDING"] * 5 + ["APPROVED"] * 2 + ["REJECTED"] * 1
            for s_idx, sr_status in enumerate(sr_specs):
                StockRequest.objects.create(
                    outlet=outlet,
                    product=all_products[s_idx],
                    status=sr_status,
                )

            PrinterConfig.objects.create(
                outlet=outlet,
                printers=[
                    {"name": "Main Kitchen Printer", "ip": "192.168.1.50", "port": 9100, "role": "kitchen"},
                    {"name": "Counter Bill Printer", "ip": "192.168.1.51", "port": 9100, "role": "billing"},
                ],
            )
            KOTDevice.objects.create(
                device_id="DEMO-KOT-DEVICE-001",
                registered_by=employees[0],
                is_logged_in=False,
                is_active=True,
            )

            # 14. Inventory: 5 Suppliers, 30 Items, ~150 StockTransactions over 60 days
            suppliers = []
            supplier_specs = [
                ("FreshFarm Vegetables", "9845000001", "orders@freshfarm.in", "Yeshwanthpur APMC Yard, Bengaluru"),
                ("Nandini Dairy Distributors", "9845000002", "supply@nandinidist.in", "Koramangala 4th Block, Bengaluru"),
                ("Deccan Spices & Grains", "9845000003", "sales@deccanspices.in", "KR Market, Bengaluru"),
                ("Metro Meat & Poultry", "9845000004", "dispatch@metromeat.in", "Shivajinagar, Bengaluru"),
                ("EcoPack Food Containers", "9845000005", "hello@ecopack.in", "Peenya Industrial Area, Bengaluru"),
            ]
            for s_name, s_phone, s_email, s_addr in supplier_specs:
                suppliers.append(
                    Supplier.objects.create(
                        outlet=outlet, name=s_name, phone=s_phone, email=s_email, address=s_addr
                    )
                )

            inv_specs = [
                ("Basmati Rice", "kg", Decimal("15.00"), cat_products["Rice & Biryani"][0]),
                ("Paneer Block", "kg", Decimal("8.00"), cat_products["Starters"][0]),
                ("Fresh Chicken", "kg", Decimal("10.00"), cat_products["Main Course Non-Veg"][0]),
                ("Mutton Curry Cut", "kg", Decimal("6.00"), cat_products["Main Course Non-Veg"][3]),
                ("Whole Wheat Atta", "kg", Decimal("20.00"), cat_products["Breads"][0]),
                ("Refined Flour (Maida)", "kg", Decimal("15.00"), cat_products["Breads"][2]),
                ("Cooking Oil", "l", Decimal("12.00"), None),
                ("Desi Ghee", "l", Decimal("5.00"), None),
                ("Fresh Cream", "l", Decimal("4.00"), None),
                ("Salted Butter", "kg", Decimal("5.00"), None),
                ("Tomatoes", "kg", Decimal("10.00"), None),
                ("Onions", "kg", Decimal("15.00"), None),
                ("Potatoes", "kg", Decimal("12.00"), None),
                ("Green Chillies", "kg", Decimal("2.00"), None),
                ("Ginger Garlic Paste", "kg", Decimal("3.00"), None),
                ("Mozzarella Cheese", "kg", Decimal("6.00"), cat_products["Pizza & Burgers"][0]),
                ("Pizza Dough Balls", "pcs", Decimal("25.00"), cat_products["Pizza & Burgers"][1]),
                ("Burger Buns", "pcs", Decimal("30.00"), cat_products["Pizza & Burgers"][5]),
                ("Hakka Noodles Pack", "pkt", Decimal("15.00"), cat_products["Chinese"][2]),
                ("Soy Sauce", "l", Decimal("3.00"), None),
                ("Assam Tea Leaves", "kg", Decimal("3.00"), cat_products["Beverages"][0]),
                ("Filter Coffee Powder", "kg", Decimal("3.00"), cat_products["Beverages"][1]),
                ("Full Cream Milk", "l", Decimal("15.00"), None),
                ("Curd / Yogurt", "kg", Decimal("8.00"), cat_products["Beverages"][3]),
                ("Takeaway Containers", "box", Decimal("5.00"), None),
                ("Paper Napkins", "pkt", Decimal("10.00"), None),
                ("Mineral Water 1L", "pcs", Decimal("24.00"), cat_products["Beverages"][9]),
                ("Frozen Prawns", "kg", Decimal("4.00"), cat_products["Main Course Non-Veg"][7]),
                ("Gulab Jamun Mix", "pkt", Decimal("5.00"), cat_products["Desserts"][0]),
                ("Saffron Strands", "g", Decimal("10.00"), None),
            ]

            for i_idx, (i_name, unit, threshold, linked_prod) in enumerate(inv_specs):
                item = InventoryItem.objects.create(
                    outlet=outlet,
                    name=i_name,
                    sku=f"SKU-{i_idx + 1:03d}",
                    linked_product=linked_prod,
                    unit=unit,
                    current_stock=Decimal("0.00"),
                    low_stock_threshold=threshold,
                )

                # Build 5 transactions per item (= 150 total) so net sum == current_stock >= 0
                is_zero = i_idx in (27, 29)
                is_low = i_idx in (13, 14, 19, 20, 28)

                if is_zero:
                    tx_plan = [
                        ("purchase", Decimal("20.00")),
                        ("sale", Decimal("-12.00")),
                        ("damage", Decimal("-3.00")),
                        ("return", Decimal("5.00")),
                        ("sale", Decimal("-10.00")),
                    ]
                elif is_low:
                    tx_plan = [
                        ("purchase", threshold + Decimal("10.00")),
                        ("sale", Decimal("-8.00")),
                        ("damage", Decimal("-2.00")),
                        ("adjustment", Decimal("-1.00")),
                        ("return", Decimal("0.50")),
                    ]
                else:
                    tx_plan = [
                        ("purchase", threshold + Decimal("30.00")),
                        ("sale", Decimal("-10.00")),
                        ("return", Decimal("4.00")),
                        ("damage", Decimal("-2.00")),
                        ("adjustment", Decimal("-3.00")),
                    ]

                net_stock = Decimal("0.00")
                for t_idx, (tx_type, qty) in enumerate(tx_plan):
                    tx_dt = now - timedelta(days=55 - t_idx * 11, hours=rng.randint(1, 8))
                    if tx_dt > now:
                        tx_dt = now - timedelta(minutes=30)
                    tx = StockTransaction.objects.create(
                        item=item,
                        transaction_type=tx_type,
                        quantity=qty,
                        supplier=rng.choice(suppliers) if tx_type in ("purchase", "return") else None,
                        notes=f"Demo {tx_type} entry",
                        created_at=tx_dt,
                    )
                    StockTransaction.objects.filter(id=tx.id).update(created_at=tx_dt)
                    net_stock += qty

                item.current_stock = net_stock
                item.save(update_fields=["current_stock"])

            # 15. 60 Expenses over 90 days
            expense_templates = [
                ("Monthly Kitchen Rent", "Monthly outlet lease payment", Decimal("45000.00")),
                ("Staff Salaries", "Monthly payroll disbursement", Decimal("85000.00")),
                ("Electricity Bill", "BESCOM commercial power bill", Decimal("14500.00")),
                ("Commercial LPG Cylinders", "Kitchen gas cylinder refill", Decimal("9200.00")),
                ("Fresh Vegetables Purchase", "Daily APMC market greens & veggies", Decimal("3400.00")),
                ("Dairy & Paneer Supply", "Milk, curd, butter and fresh paneer", Decimal("4100.00")),
                ("Takeaway Packaging", "Biodegradable containers & paper bags", Decimal("2800.00")),
                ("Equipment Repairs", "Tandoor & chiller maintenance", Decimal("1950.00")),
                ("Local Marketing", "Social media & flyers promotion", Decimal("3000.00")),
            ]
            for e_idx in range(60):
                title, desc, base_amt = expense_templates[e_idx % len(expense_templates)]
                exp_dt = now - timedelta(days=rng.randint(0, 89), hours=rng.randint(1, 6))
                if exp_dt > now:
                    exp_dt = now - timedelta(minutes=20)
                exp = Expense.objects.create(
                    outlet=outlet,
                    title=title,
                    description=desc,
                    amount=base_amt,
                    expense_date=exp_dt,
                )
                Expense.objects.filter(id=exp.id).update(expense_date=exp_dt, created_at=exp_dt)

            # 16. Helpdesk: 5 Tickets across OPEN, IN_PROGRESS, CLOSED (1 with image)
            ticket_specs = [
                ("Receipt printer paper jam", "Billing printer stops mid-bill during rush hours.", "OPEN", True),
                ("Need menu price update training", "New POS cashier needs quick walkthrough on variants.", "OPEN", False),
                ("KOT screen sound alert low", "Kitchen display chime volume is too soft.", "IN_PROGRESS", False),
                ("GST summary clarification", "Verify 12% slab items in monthly sales report.", "IN_PROGRESS", False),
                ("Table QR stand replacement", "Table 4 QR acrylic stand cracked.", "CLOSED", False),
            ]
            for t_idx, (t_title, t_desc, t_status, with_img) in enumerate(ticket_specs):
                t_dt = now - timedelta(days=t_idx * 4 + 1)
                ticket = Ticket.objects.create(
                    title=t_title,
                    description=t_desc,
                    outlet=outlet,
                    raised_by=owner_user,
                    status=t_status,
                )
                Ticket.objects.filter(id=ticket.id).update(created_at=t_dt, updated_at=t_dt)
                if with_img:
                    tm = TicketMedia.objects.create(ticket=ticket)
                    tm.file.save("ticket_sample.png", ContentFile(_make_png_bytes((185, 28, 28), size=(160, 160))), save=True)

            # Part C: Self-check inside transaction
            self._run_self_checks(company, outlet, no_live_orders, now)

            row_counts = []
            for label, model, _ in targets:
                if label.startswith("users.CustomUser"):
                    row_counts.append(("users.CustomUser (total)", User.objects.count()))
                else:
                    row_counts.append((label, model.objects.count()))
            row_counts.append(("v1.Plan", Plan.objects.count()))

            orders_by_status = {}
            for st in Order.objects.values_list("status", flat=True):
                orders_by_status[st] = orders_by_status.get(st, 0) + 1

            return {
                "company_id": company.id,
                "outlet_id": outlet.id,
                "plan_valid_till": plan_valid_till,
                "backup_path": backup_path,
                "row_counts": row_counts,
                "orders_by_status": orders_by_status,
                "logins": created_logins,
            }

    def _run_self_checks(self, company, outlet, no_live_orders, now):
        assert Company.objects.count() == 1, "Expected exactly 1 company"
        assert Outlet.objects.count() == 1, "Expected exactly 1 outlet"
        assert Employee.objects.count() == 10, f"Expected 10 employees, got {Employee.objects.count()}"
        assert Product.objects.count() == 130, f"Expected 130 products, got {Product.objects.count()}"
        assert Category.objects.count() == 13, f"Expected 13 categories, got {Category.objects.count()}"
        assert Menu.objects.count() == 3, f"Expected 3 menus, got {Menu.objects.count()}"
        assert SpecialMenu.objects.count() == 3, f"Expected 3 special menus, got {SpecialMenu.objects.count()}"
        assert Table.objects.count() == 15, f"Expected 15 tables, got {Table.objects.count()}"

        for order in Order.objects.prefetch_related("items", "payments"):
            assert order.order_date <= now, f"Order {order.order_number} is in the future"
            item_sum = sum((i.total_price for i in order.items.all()), Decimal("0.00"))
            assert order.total_price == item_sum, f"Order {order.order_number} total {order.total_price} != items {item_sum}"
            if order.status == "settled":
                pay_sum = sum((p.amount for p in order.payments.all()), Decimal("0.00"))
                assert order.total_price == pay_sum, f"Order {order.order_number} total {order.total_price} != payments {pay_sum}"

        kot_count = Order.objects.filter(status__in=KITCHEN_STATUSES).count()
        expected_kot = 0 if no_live_orders else 8
        assert kot_count == expected_kot, f"Expected {expected_kot} KOT orders, got {kot_count}"

        for table in Table.objects.select_related("current_order"):
            if table.current_order is not None:
                assert table.current_order.status not in CLOSED_STATUSES, f"Table {table.id} has closed current_order"
                assert table.current_order.table_number_id == table.id, f"Table {table.id} current_order belongs to another table"

        active_plan = get_company_active_plan_assignment(company)
        assert active_plan is not None and active_plan.plan.plan_name == "Ultra Free", "Company active plan is not Ultra Free"
