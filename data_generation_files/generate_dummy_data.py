import os
import django
import random
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'pos.settings')
django.setup()

from v1.models import (
    Outlet, Category, Product, ProductVariant, Table, Employee, Company,
    Order, OrderItem, OrderPayment, KOT, Customer, Expense, RefundNote, Coupon
)
from django.contrib.auth import get_user_model

User = get_user_model()

def generate_data(outlet_id=5):
    try:
        outlet = Outlet.objects.get(id=outlet_id)
        print(f"Generating comprehensive data for Outlet: {outlet.outlet_name}")
    except Outlet.DoesNotExist:
        print(f"Error: Outlet with ID {outlet_id} does not exist.")
        return

    company = outlet.company
    
    # 1. Fetch Existing Employees (Since you mentioned users already exist)
    employees = list(Employee.objects.filter(company=company))
    if not employees:
        print("Warning: No employees found for this company. Generating dummy employees just in case.")
        user, _ = User.objects.get_or_create(username='dummy_user_1', defaults={'email': 'dummy@test.com'})
        employees.append(Employee.objects.create(company=company, user=user, first_name="John", last_name="Doe", role="pos_staff", email="john@test.com", is_active=True))
    
    # 2. Categories, Products & Variants
    categories = list(Category.objects.filter(outlet=outlet))
    if not categories:
        categories.append(Category.objects.create(outlet=outlet, name="Starters"))
        categories.append(Category.objects.create(outlet=outlet, name="Mains"))
        categories.append(Category.objects.create(outlet=outlet, name="Beverages"))

    products = list(Product.objects.filter(outlet=outlet))
    if not products:
        products.append(Product.objects.create(outlet=outlet, category=categories[0], name="Paneer Tikka", price=250.0, is_veg=True))
        products.append(Product.objects.create(outlet=outlet, category=categories[0], name="Chicken Wings", price=300.0, is_veg=False))
        products.append(Product.objects.create(outlet=outlet, category=categories[1], name="Butter Chicken", price=450.0, is_veg=False))
        products.append(Product.objects.create(outlet=outlet, category=categories[1], name="Dal Makhani", price=200.0, is_veg=True))
        products.append(Product.objects.create(outlet=outlet, category=categories[2], name="Coke", price=60.0, is_veg=True))
    
    variants = list(ProductVariant.objects.filter(product__in=products))
    if not variants:
        variants.append(ProductVariant.objects.create(product=products[0], name="Spicy", price=270.0))
        variants.append(ProductVariant.objects.create(product=products[-1], name="Large", price=90.0))

    # Mark some products and variants as out of stock
    p_out = random.choice(products)
    p_out.is_stock_out = True
    p_out.save()
    if variants:
        v_out = random.choice(variants)
        v_out.is_stock_out = True
        v_out.save()

    # 3. Tables
    tables = list(Table.objects.filter(outlet=outlet))
    if not tables:
        for i in range(1, 11):
            tables.append(Table.objects.create(outlet=outlet, table_number=i, table_id=f"T{i}", location=random.choice(["Main Hall", "Balcony", "Private Room"])))

    # 4. Customers Data Bank
    customers_data = [
        {"name": "Alice Brown", "phone": "9876543210"},
        {"name": "Bob Green", "phone": "9876543211"},
        {"name": "Charlie White", "phone": "9876543212"},
        {"name": "Diana Prince", "phone": "9876543213"},
    ]

    # 5. Expenses
    expense_titles = ["Milk Purchase", "Vegetables", "Cleaning Supplies", "Stationery", "Repairs", "Electricity", "Internet", "Water Bill"]
    for i in range(30):
        Expense.objects.create(
            outlet=outlet,
            title=random.choice(expense_titles),
            description="Generated dummy expense.",
            amount=Decimal(random.randint(500, 5000)),
            expense_date=timezone.now() - timedelta(days=random.randint(0, 30))
        )

    # 6. Coupon
    coupon, _ = Coupon.objects.get_or_create(
        outlet=outlet,
        coupon_code="SUMMER20",
        defaults={"discount_type": "percentage", "discount_value": Decimal('20.00'), "min_cart_value": Decimal('500.00')}
    )

    # 7. Generate Diverse Orders
    print("Generating 300 orders with diverse statuses and minute details...")
    
    order_statuses = ['draft', 'pending', 'processing', 'ready', 'completed', 'payment_pending', 'settled', 'cancelled', 'rejected', 'pending_confirmation']
    payment_statuses = ['pending', 'initiated', 'success', 'failed', 'cancelled']
    payment_modes = ['upi', 'cash', 'card', 'coupon', 'pine_labs_card']
    upi_types = ['gpay', 'phonepe', 'paytm']
    
    for i in range(300):
        is_dine_in = random.choice([True, False])
        table = random.choice(tables) if is_dine_in else None
        
        order_date = timezone.now() - timedelta(days=random.randint(0, 30), hours=random.randint(0, 23), minutes=random.randint(0, 59))
        
        # Weigh heavily towards settled/completed, but include all statuses
        status_choice = random.choices(
            order_statuses,
            weights=[2, 5, 5, 5, 25, 5, 45, 5, 1, 2] # percentages summing to 100
        )[0]
        
        # Determine payment status based on order status logic
        if status_choice in ['completed', 'settled']:
            pay_status = 'success'
        elif status_choice in ['cancelled', 'rejected']:
            pay_status = random.choice(['cancelled', 'failed'])
        elif status_choice == 'payment_pending':
            pay_status = 'pending'
        else:
            pay_status = random.choice(payment_statuses)

        mode_choice = random.choice(payment_modes)

        order = Order.objects.create(
            outlet=outlet,
            order_number=f"ORD-{random.randint(1000000, 9999999)}",
            order_date=order_date,
            total_price=0,
            gst=0,
            status=status_choice,
            mode=mode_choice,
            table_number=table,
            payment_status=pay_status,
            note=random.choice(["", "No spicy", "Extra cutlery", "Allergies: Peanuts", "Make it quick!"]),
            upi_type=random.choice(upi_types) if mode_choice == 'upi' else None,
            pine_transaction_number=f"PT-{random.randint(1000,9999)}" if mode_choice == 'pine_labs_card' else None
        )

        total_price = Decimal('0.00')
        items_for_kot = []
        
        # Order Items with detailed statuses
        for _ in range(random.randint(1, 6)):
            prod = random.choice(products)
            use_variant = random.choice([True, False]) if variants else False
            var = random.choice(variants) if use_variant else None
            
            qty = random.randint(1, 4)
            price_per_item = var.price if var else prod.price
            price = price_per_item * Decimal(str(qty))
            total_price += price
            
            # Item status matches order status somewhat logically
            if status_choice in ['completed', 'settled', 'ready']:
                item_status = 'ready'
            elif status_choice == 'processing':
                item_status = 'processing'
            elif status_choice in ['cancelled', 'rejected']:
                item_status = 'rejected'
            else:
                item_status = 'pending'
            
            OrderItem.objects.create(
                order=order,
                product=prod,
                product_variant=var,
                quantity=qty,
                price=price_per_item,
                total_price=price,
                status=item_status
            )
            name = var.name if var else prod.name
            items_for_kot.append({"product_id": var.id if var else prod.id, "product_name": name, "quantity": qty})

        gst = total_price * Decimal('0.05')
        
        # Apply coupon logic
        discount_amount = Decimal('0.00')
        if mode_choice == 'coupon' and total_price >= Decimal(str(coupon.min_cart_value)):
            discount_amount = (total_price * Decimal(str(coupon.discount_value))) / Decimal('100')
        
        order.total_price = total_price + gst - discount_amount
        order.gst = gst
        order.save()
        
        # Override the order_date to avoid auto_now messing it up
        Order.objects.filter(id=order.id).update(order_date=order_date)

        # KOT Logic
        if status_choice not in ['draft', 'cancelled', 'rejected']:
            kot = KOT.objects.create(
                table=table,
                order=order,
                kot_number=random.randint(1, 100),
                items=items_for_kot
            )
            KOT.objects.filter(id=kot.id).update(created_at=order_date)
            
            # Simulate a follow-up KOT for add-ons (happens in ~20% of orders)
            if random.random() > 0.8:
                kot2 = KOT.objects.create(table=table, order=order, kot_number=random.randint(101, 200), items=[items_for_kot[0]])
                KOT.objects.filter(id=kot2.id).update(created_at=order_date + timedelta(minutes=15))

        # Payment Logic
        if pay_status == 'success':
            op = OrderPayment.objects.create(
                order=order,
                amount=order.total_price,
                payment_mode=order.mode,
                transaction_id=f"TXN-{random.randint(1000000, 9999999)}"
            )
            OrderPayment.objects.filter(id=op.id).update(created_at=order_date)

        # Customer link
        if random.random() > 0.4:
            c_data = random.choice(customers_data)
            Customer.objects.create(name=c_data['name'], phone_number=c_data['phone'], order=order)
        elif random.random() > 0.8: # unique walk-in with a name
            Customer.objects.create(name=f"Walk-in {random.randint(1,999)}", phone_number=f"9999{random.randint(100000,999999)}", order=order)

        # Refunds
        if status_choice == 'settled' and random.random() > 0.95:
            RefundNote.objects.create(
                order=order,
                refund_title="Partial Refund - Item missing",
                refund_amount=order.total_price * Decimal('0.2')
            )
            
    # Randomly set Table statuses to cover Table Utilization perfectly
    table_statuses = ['empty', 'running', 'printing', 'paid', 'running_kot', 'pending_counter_confirmation']
    for table in tables:
        table.status = random.choice(table_statuses)
        table.save()

    print("Successfully pushed highly detailed dummy data into Outlet ID 5!")

if __name__ == "__main__":
    generate_data(outlet_id=5)
