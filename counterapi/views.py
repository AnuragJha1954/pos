import random
import string
import requests 

from decimal import Decimal

from django.template.loader import render_to_string
from django.forms.models import model_to_dict
from django.utils.dateformat import format as date_format

from django.shortcuts import render
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.timezone import localtime
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.conf import settings

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from firebase_admin import messaging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.authtoken.models import Token
from rest_framework.pagination import PageNumberPagination
from userauth.security import IsCompanyStaff, OptionalTokenAuthentication

from datetime import timedelta,datetime

from streamlit import table

from .serializers import ( 
    CategorySerializer,
    ProductSerializer,
    OrderItemSerializer,
    OrderSerializer,
    CustomerSerializer,
    OrderListSerializer,
    OrderItemListSerializer,
    CustomerListSerializer,
    StockRequestSerializer,
    TableSerializer,
    TableOrderSerializer,
    ExpenseSerializer,
    
)

from users.models import CustomUser
from v1.models import (
    Company,
    Outlet,
    OutletAccess,
    Category,
    Product,
    ProductVariant,
    Order,
    OrderItem, 
    Customer,
    StockRequest,
    Employee,
    PlanAssignment,
    Plan,
    Table,
    Expense,
    KOT,
    OrderPayment,
    KOTDevice,
    )






# Create your views here.








@swagger_auto_schema(
    method='get',
    manual_parameters=[
        openapi.Parameter(
            'outlet_id',
            openapi.IN_PATH,
            description="ID of the outlet for which categories are being fetched",
            type=openapi.TYPE_INTEGER,
            required=True,
        )
    ],
    responses={
        200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "error": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Indicates if the request was successful"),
                "details": openapi.Schema(type=openapi.TYPE_STRING, description="Details about the response"),
                "categories": openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_STRING),
                    description="List of category names for the specified outlet",
                ),
            },
        ),
        404: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "error": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Indicates if the request failed"),
                "details": openapi.Schema(type=openapi.TYPE_STRING, description="Error details, e.g., 'Not Found'"),
            },
        ),
        500: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "error": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Indicates if an internal server error occurred"),
                "details": openapi.Schema(type=openapi.TYPE_STRING, description="Details about the server error"),
            },
        ),
    },
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def category_list(request, outlet_id):
    try:
        # Fetch the outlet to ensure it exists
        outlet = get_object_or_404(Outlet, id=outlet_id)

        # Fetch category names for the specified outlet
        category_names = Category.objects.filter(outlet=outlet).values_list('name', flat=True)

        return Response({
            "error": False,
            "details": "Categories fetched successfully",
            "categories": list(category_names),
        }, status=200)
    except Exception as e:
        return Response({
            "error": True,
            "details": f"An error occurred: {str(e)}"
        }, status=500)








@swagger_auto_schema(
    method='get',
    responses={
        200: openapi.Response(
            description='Products fetched successfully',
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "error": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    "details": openapi.Schema(type=openapi.TYPE_STRING),
                    "products": openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                "id": openapi.Schema(type=openapi.TYPE_INTEGER),
                                "name": openapi.Schema(type=openapi.TYPE_STRING),
                                "price": openapi.Schema(type=openapi.TYPE_NUMBER),
                                "description": openapi.Schema(type=openapi.TYPE_STRING),
                                "gst_percentage": openapi.Schema(type=openapi.TYPE_NUMBER),
                                "is_gst_inclusive": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                "created_at": openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                                "updated_at": openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                                "category": openapi.Schema(type=openapi.TYPE_STRING),
                                "variants": openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            "id": openapi.Schema(type=openapi.TYPE_INTEGER),
                                            "name": openapi.Schema(type=openapi.TYPE_STRING),
                                            "price": openapi.Schema(type=openapi.TYPE_NUMBER),
                                            "is_gst_inclusive": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                            "extra_description": openapi.Schema(type=openapi.TYPE_STRING),
                                            "created_at": openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                                            "updated_at": openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                                        }
                                    )
                                ),
                                "image_url": openapi.Schema(type=openapi.TYPE_STRING, description="Absolute URL of the product image")
                            }
                        )
                    ),
                }
            )
        ),
        500: openapi.Response(
            description='Internal Server Error',
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "error": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    "details": openapi.Schema(type=openapi.TYPE_STRING),
                }
            )
        )
    }
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def product_list(request, outlet_id):
    try:
        # Get the search query parameter
        search_query = request.GET.get('product')

        # Check GST enabled status
        outlet = Outlet.objects.select_related('company').get(id=outlet_id)
        gst_enabled = outlet.company.gst_enabled
        
        # Retrieve all products base queryset
        base_products = Product.objects.filter(outlet__id=outlet_id).select_related('category').prefetch_related('variants').all()
        
        # Apply search filter if provided
        if search_query:
            base_products = base_products.filter(name__icontains=search_query)
        
        # Separate in-stock and stock-out products
        in_stock_products = base_products.filter(is_stock_out=False)
        stock_out_products = base_products.filter(is_stock_out=True)
        
        # Function to group products by category
        def group_by_category(products_queryset):
            category_dict = {}
            for product in products_queryset:
                category_id = product.category.id
                category_name = product.category.name

                if category_id not in category_dict:
                    category_dict[category_id] = {
                        "category_id": category_id,
                        "category_name": category_name,
                        "items": []
                    }

                product_data = ProductSerializer(product).data

                # Rename keys and structure to match frontend format
                formatted_product = {
                    "id": product_data["id"],
                    "name": product_data["name"],
                    "price": product_data.get("price"),
                    "description": product_data.get("description"),
                    "gst_percent": product_data.get("gst_percentage"),  # renamed key
                    "is_gst_inclusive": product_data.get("is_gst_inclusive"),
                    "created_at": product_data.get("created_at"),
                    "updated_at": product_data.get("updated_at"),
                    "category_id": category_id,
                    "category_name": category_name,
                    "image_url": product_data.get("image_url"),
                    "is_veg": product_data.get("is_veg"),
                    "is_stock_out": product_data.get("is_stock_out"),
                    "variants": [
                        {
                            "id": v["id"],
                            "name": v["name"],
                            "price": v["price"],
                            **({"is_gst_inclusive": v["is_gst_inclusive"]} if gst_enabled else {}),
                            "extra_description": v.get("extra_description", []),
                            "created_at": v.get("created_at"),
                            "updated_at": v.get("updated_at"),
                            "is_stock_out": v.get("is_stock_out")
                        }
                        for v in product_data.get("variants", [])
                    ],
                }

                # Dynamically remove GST fields if disabled
                if not gst_enabled:
                    formatted_product.pop("gst_percent", None)
                    formatted_product.pop("is_gst_inclusive", None)

                category_dict[category_id]["items"].append(formatted_product)
            return list(category_dict.values())

        # Build final response matching frontend requirement
        response_data = {
            "error": False,
            "message": "Products fetched successfully",  # renamed from 'details'
            "products": group_by_category(in_stock_products),  # renamed from 'categories'
            "stock_out_categories": group_by_category(stock_out_products)
        }

        return Response(response_data, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response({
            "error": True,
            "message": f"An error occurred: {str(e)}"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# def product_list(request,outlet_id):
#     try:
#         # Get the search query parameter
#         search_query = request.GET.get('product')
        
#         # Retrieve all products base query set
#         base_products = Product.objects.filter(outlet_id=outlet_id).select_related('category').prefetch_related('variants').all()
        
#         # Apply search filter if search query is provided
#         if search_query:
#             base_products = base_products.filter(name__icontains=search_query)
        
        
#         # Separate in-stock and stock-out products
#         in_stock_products = base_products.filter(is_stock_out=False)
#         stock_out_products = base_products.filter(is_stock_out=True)
        
#         # Function to group products by category
#         def group_by_category(products_queryset):
#             category_dict = {}
#             for product in products_queryset:
#                 category_id = product.category.id
#                 category_name = product.category.name
#                 if category_id not in category_dict:
#                     category_dict[category_id] = {
#                         "category_id": category_id,
#                         "category_name": category_name,
#                         "items": []
#                     }
#                 product_data = ProductSerializer(product).data
#                 category_dict[category_id]["items"].append(product_data)
#             return list(category_dict.values())

#         # # Group products by category
#         # category_dict = {}
#         # for product in products:
#         #     category_id = product.category.id
#         #     category_name = product.category.name

#         #     # Initialize the category in the dictionary if not already present
#         #     if category_id not in category_dict:
#         #         category_dict[category_id] = {
#         #             "category_id": category_id,
#         #             "category_name": category_name,
#         #             "items": []
#         #         }

#         #     # Serialize the product and append it to the category's items
#         #     product_data = ProductSerializer(product).data
#         #     category_dict[category_id]["items"].append(product_data)

#         response_data = {
#             "error": False,
#             "details": "Products fetched successfully",
#             "categories": group_by_category(in_stock_products),
#             "stock_out_categories": group_by_category(stock_out_products),
#         }
         
#         return Response(response_data, status=status.HTTP_200_OK)
        
#         # # Convert the dictionary to a list
#         # response_data = list(category_dict.values())

#         # return Response({
#         #     "error": False,
#         #     "details": "Products fetched successfully",
#         #     "categories": response_data
#         # })
#     except Exception as e:
#         return Response({
#             "error": True,
#             "details": f"An error occurred: {str(e)}"
#         }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        
        
        


def send_order_notification(registration_token):
    try:
        message = messaging.Message(
            notification=messaging.Notification(
                title="Order Received",
                body="New Order Alert",
            ),
            token=registration_token,
        )

        response = messaging.send(message)
        return {
            "error": False,
            "detail": "Message sent successfully and response from firebase is"+ response
        }

    except Exception as e:
        return {
            "error": True,
            "detail": str(e)
        }


# {
#   "customer": {
#     "name": "John Doe",
#     "phone_number": "1234567890"
#   },
#   "items": [
#     {
#       "product": 1,
#       "quantity": 2
#     },
#     {
#       "product_variant": 5,
#       "quantity": 1
#     }
#   ],
#   "address": "123, Main Street, City, State, ZIP",
#   "mode": "cash"
# }

# 🔥 KOT ACCESS CHECK
def has_kot_access(user):
    from userauth.security import get_user_company
    company = get_user_company(user)
    return bool(company and company.has_kot)


def generate_order_number():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))

place_order_request_schema = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    required=['customer', 'items'],
    properties={
        'table_id': openapi.Schema(
            type=openapi.TYPE_INTEGER,
            description="Required for dine-in orders"
        ),

        'is_draft': openapi.Schema(
            type=openapi.TYPE_BOOLEAN,
            description="Set true to save as draft"
        ),

        'payment_mode': openapi.Schema(
            type=openapi.TYPE_STRING,
            enum=['upi', 'cash', 'coupon'],
            description="Required for takeaway orders"
        ),

        'upi_type': openapi.Schema(
            type=openapi.TYPE_STRING,
            enum=['gpay', 'phonepe', 'paytm'],
            description="Required only if payment_mode = upi"
        ),

        'amount': openapi.Schema(
            type=openapi.TYPE_NUMBER,
            format='decimal',
            description="Paid amount (optional, defaults to total)"
        ),

        'customer': openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['name', 'phone_number'],
            properties={
                'name': openapi.Schema(type=openapi.TYPE_STRING),
                'phone_number': openapi.Schema(type=openapi.TYPE_STRING),
            }
        ),

        'items': openapi.Schema(
            type=openapi.TYPE_ARRAY,
            items=openapi.Items(
                type=openapi.TYPE_OBJECT,
                required=['quantity'],
                properties={
                    'product': openapi.Schema(
                        type=openapi.TYPE_INTEGER,
                        description="Product ID (either product OR variant required)"
                    ),
                    'product_variant': openapi.Schema(
                        type=openapi.TYPE_INTEGER,
                        description="Variant ID"
                    ),
                    'quantity': openapi.Schema(
                        type=openapi.TYPE_INTEGER,
                        minimum=1
                    ),
                }
            )
        ),
    }
)

@swagger_auto_schema(
    method='post',
    operation_description="""
Place Order API

### Order Types:
- 🧾 Draft → No processing
- 🍽️ Dine-in → Sent to KOT, pay later
- 🛍️ Takeaway → Payment required immediately

### Payment Modes (Takeaway Only):
- UPI (requires upi_type)
- Cash
- Coupon
""",
    request_body=place_order_request_schema,
    responses={
        200: openapi.Response(
            description="Order created successfully",
            examples={
                "application/json": {
                    "error": False,
                    "data": {
                        "order_id": 1,
                        "order_number": "AB12CD34",
                        "status": "settled",
                        "payment_status": "success",
                        "total_price": 500,
                        "gst": 50,
                        "customer": {
                            "name": "Anurag",
                            "phone_number": "9999999999"
                        },
                        "table": None,
                        "items": [
                            {
                                "product_name": "Burger",
                                "variant_name": None,
                                "quantity": 2,
                                "price": 200,
                                "gst": 20
                            }
                        ]
                    },
                    "payment": {
                        "required": True,
                        "mode": "upi",
                        "upi_type": "gpay",
                        "status": "success"
                    }
                }
            }
        ),

        400: openapi.Response(
            description="Invalid request (e.g., missing payment_mode for takeaway)"
        ),

        500: openapi.Response(
            description="Internal server error"
        )
    }
)
@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def place_order(request, outlet_id):
    try:
        data = request.data

        customer_data = data.get("customer")
        items_data = data.get("items", [])
        table_id = data.get("table_id")
        is_draft = data.get("is_draft", False)
        # 🔥 QR ORDER FLAG
        is_qr = data.get("is_qr", False)

        payment_mode = data.get("payment_mode")
        upi_type = data.get("upi_type")

        order_number = generate_order_number()

        # 🔥 GET OUTLET AND CHECK GST STATUS
        outlet = Outlet.objects.select_related('company').get(id=outlet_id)
        gst_enabled = outlet.company.gst_enabled

        is_takeaway = not bool(table_id)

        # -----------------------------------------
        # STATUS DECISION
        # -----------------------------------------
        if is_draft:
            order_status = "draft"
            payment_required = False

        elif is_takeaway:
            order_status = "payment_pending"
            payment_required = True
        
        # 🔥 QR ORDER
        elif is_qr:
            order_status = "pending_confirmation"
            payment_required = False

        else:
            order_status = "pending"
            payment_required = False

        # -----------------------------------------
        # TABLE + EXISTING ORDER FLOW
        # -----------------------------------------
        table = None
        existing_order = None

        if table_id:

            table = Table.objects.get(id=table_id)

            # 🔥 USE EXISTING ORDER
            from v1.order_status import CLOSED_STATUSES
            if (
                table.current_order and
                table.current_order.status not in CLOSED_STATUSES
            ):

                existing_order = table.current_order

                order = existing_order

                from pinelabsapi.models import PineLabsTransaction
                if PineLabsTransaction.objects.filter(order=order, status="initiated").exists():
                    return JsonResponse(
                        {
                            "error": True,
                            "code": "PAYMENT_IN_PROGRESS",
                            "message": "Payment is in progress on the card machine. Please wait or cancel it first.",
                        },
                        status=400,
                    )

                from v1.order_helpers import attach_order_customer
                customer = attach_order_customer(order, customer_data)

                # ==========================================
                # 🔥 DRAFT TO PENDING FLOW
                # ==========================================
                if (
                    order.status == 'draft'
                    and not is_draft
                ):

                    order.status = 'pending'
                    order.save()

                    existing_items = order.items.all()

                    processed_items = []

                    for item in existing_items:

                        processed_items.append({
                            "order_item_id": item.id,

                            "product_name": (
                                item.product.name
                                if item.product else None
                            ),

                            "variant_name": (
                                item.product_variant.name
                                if item.product_variant else None
                            ),

                            "quantity": item.quantity,

                            "price": str(item.price),

                            "gst": str(item.gst),

                            "total_price": str(item.total_price),

                            "status": item.status
                        })

                    # 🔥 CREATE KOT
                    last_kot = KOT.objects.filter(
                        table=table
                    ).order_by('-kot_number').first()

                    next_kot_number = 1

                    if last_kot:
                        next_kot_number = (
                            last_kot.kot_number + 1
                        )

                    KOT.objects.create(
                        table=table,
                        order=order,
                        kot_number=next_kot_number,
                        items=processed_items
                    )

                    table.status = "running_kot"
                    table.save()

                    return JsonResponse({
                        "error": False,

                        "message": (
                            "Draft order moved to pending."
                        ),

                        "data": {
                            "order_id": order.id,

                            "order_number": order.order_number,

                            "status": order.status,

                            "payment_status": (
                                order.payment_status
                            ),

                            "total_price": float(
                                order.total_price
                            ),

                            "gst": float(order.gst),

                            "customer": customer.name,

                            "table": table.table_number,

                            "items": processed_items
                        }
                    })

                # 🔥 REOPEN COMPLETED / PAYMENT_PENDING ORDER
                elif order.status in [
                    'completed',
                    'ready',
                    'payment_pending'
                ] and not is_draft:

                    order.status =  (
                        'pending_confirmation'
                        if is_qr
                        else 'pending'
                    )
                    order.save()

            # ==========================================
            # 🔥 CREATE NEW ORDER
            # ==========================================
            else:

                order = Order.objects.create(
                    outlet_id=outlet_id,
                    order_number=order_number,
                    total_price=Decimal("0.00"),
                    gst=Decimal("0.00"),
                    status=order_status,
                    payment_status="pending"
                )

                table.current_order = order
                table.status = "running"

                table.save()

                order.table_number = table
                order.save()

                from v1.order_helpers import attach_order_customer
                customer = attach_order_customer(order, customer_data)

        # ==========================================
        # 🔥 TAKEAWAY FLOW
        # ==========================================
        else:

            order = Order.objects.create(
                outlet_id=outlet_id,
                order_number=order_number,
                total_price=Decimal("0.00"),
                gst=Decimal("0.00"),
                status=order_status,
                payment_status="pending"
            )

            from v1.order_helpers import attach_order_customer
            customer = attach_order_customer(order, customer_data)

        # -----------------------------------------
        # ITEM PROCESSING
        # -----------------------------------------
        total_price = Decimal("0.00")
        total_gst = Decimal("0.00")

        processed_items = []

        for item_data in items_data:

            product_id = item_data.get("product")
            variant_id = item_data.get("product_variant")
            quantity = item_data.get("quantity")

            if product_id:

                product = Product.objects.get(id=product_id)

                price = product.price

                gst = (
                    product.gst_percentage or
                    Decimal("0.00")
                )

                is_gst_inclusive = (
                    product.is_gst_inclusive
                )

                variant = None

            else:

                variant = ProductVariant.objects.get(
                    id=variant_id
                )

                product = variant.product

                price = variant.price

                gst = (
                    product.gst_percentage or
                    Decimal("0.00")
                )

                is_gst_inclusive = (
                    product.is_gst_inclusive
                )

            from v1.order_helpers import calculate_item_totals
            gst_amount, final_price = calculate_item_totals(
                price, quantity, gst, is_gst_inclusive, gst_enabled
            )

            item_status = (
                "draft"
                if is_draft
                else "pending"
            )

            order_item = OrderItem.objects.create(
                order=order,
                product=product if product_id else None,
                product_variant=variant,
                quantity=quantity,
                price=price,
                total_price=final_price,
                gst=gst_amount,
                status=item_status
            )

            processed_items.append({
                "order_item_id": order_item.id,

                "product_name": product.name,

                "variant_name": (
                    variant.name
                    if variant else None
                ),

                "quantity": quantity,

                "price": str(price),

                "gst": str(gst_amount),

                "total_price": str(final_price),

                "status": item_status
            })

            total_price += final_price
            total_gst += gst_amount

        # -----------------------------------------
        # UPDATE TOTALS
        # -----------------------------------------
        order.total_price = (
            order.total_price + total_price
        )

        order.gst = (
            order.gst + total_gst
        )

        # -----------------------------------------
        # PAYMENT HANDLING
        # -----------------------------------------
        start_pinelabs_txn = False
        if payment_required:
            from v1.order_status import mark_paid

            order.mode = payment_mode
            order.upi_type = upi_type
            order.needs_kitchen = bool(is_takeaway and outlet.company.has_kot)

            if payment_mode in ("card", "upi") and outlet.company.has_pine_labs:
                order.payment_status = "pending"
                order.status = "payment_pending"
                start_pinelabs_txn = True
            else:
                # Cash, coupon, or Pine Labs disabled
                mark_paid(order)

        else:

            if not existing_order:
                order.payment_status = "not_required"

        order.save()

        if start_pinelabs_txn:
            from pinelabsapi.services import (
                PineLabsAlreadyInProgressError,
                PineLabsConfigError,
                PineLabsRequestError,
                PineLabsTimeoutError,
                UPLOAD_TIMEOUT_MSG,
                fail_pinelabs_transaction,
                initiate_pinelabs_transaction,
                start_pinelabs_polling_thread,
                _broadcast_order_ws,
            )
            pending_parts = [{"amount": str(order.total_price), "payment_mode": payment_mode}]
            try:
                txn = initiate_pinelabs_transaction(
                    outlet=outlet,
                    amount=order.total_price,
                    payment_mode=payment_mode,
                    order=order,
                    pending_payments=pending_parts,
                    initiated_by=request.user if request.user.is_authenticated else None,
                )
                if txn.status == "initiated" and txn.plutus_reference_id:
                    start_pinelabs_polling_thread(txn.id)
                else:
                    fail_pinelabs_transaction(
                        txn,
                        "failed",
                        txn.response_code,
                        txn.response_message or "INIT_FAILED",
                        txn.raw_response,
                    )
                    order.refresh_from_db()
            except PineLabsTimeoutError:
                order.payment_status = "failed"
                order.status = "payment_pending"
                order.save(update_fields=["payment_status", "status", "updated_at"])
                _broadcast_order_ws(
                    outlet_id,
                    UPLOAD_TIMEOUT_MSG,
                    {
                        "order_id": order.id,
                        "status": order.status,
                        "payment_status": "failed",
                        "pine_labs_msg": UPLOAD_TIMEOUT_MSG,
                    },
                )
            except (PineLabsConfigError, PineLabsRequestError, PineLabsAlreadyInProgressError) as exc:
                err_msg = str(exc) if isinstance(exc, PineLabsConfigError) else "Unable to reach Pine Labs. Please try again."
                order.payment_status = "failed"
                order.status = "payment_pending"
                order.save(update_fields=["payment_status", "status", "updated_at"])
                _broadcast_order_ws(
                    outlet_id,
                    f"PineLabs Payment Failed: {err_msg}",
                    {
                        "order_id": order.id,
                        "status": order.status,
                        "payment_status": "failed",
                        "pine_labs_msg": err_msg.upper(),
                    },
                )

        # -----------------------------------------
        # CREATE TEMPORARY KOT
        # -----------------------------------------
        if table and not is_draft:

            last_kot = KOT.objects.filter(
                table=table
            ).order_by('-kot_number').first()

            next_kot_number = 1

            if last_kot:
                next_kot_number = (
                    last_kot.kot_number + 1
                )

            kot_items = []

            for item in processed_items:

                kot_items.append({
                    "order_item_id": item[
                        "order_item_id"
                    ],

                    "product_name": item[
                        "product_name"
                    ],

                    "variant_name": item[
                        "variant_name"
                    ],

                    "quantity": item[
                        "quantity"
                    ],

                    "price": item["price"],

                    "gst": item["gst"],

                    "total_price": item[
                        "total_price"
                    ],

                    "status": item["status"]
                })

            KOT.objects.create(
                table=table,
                order=order,
                kot_number=next_kot_number,
                items=kot_items
            )

            table.status = "running_kot"
            table.save()

        # -----------------------------------------
        # WEBSOCKET NOTIFICATION
        # -----------------------------------------
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            channel_layer = get_channel_layer()
            room_group_name = f'outlet_{outlet_id}_orders'
            
            # Broadcast the message
            async_to_sync(channel_layer.group_send)(
                room_group_name,
                {
                    'type': 'new_order_notification',
                    'message': 'new order placed',
                    'order_data': {
                        'order_id': order.id,
                        'order_number': order.order_number,
                        'total_price': float(order.total_price),
                        'table': table.table_number if table else None,
                        'is_qr': is_qr
                    }
                }
            )
        except Exception as ws_err:
            print("WebSocket Error:", ws_err)


        # -----------------------------------------
        # RESPONSE
        # -----------------------------------------
        return JsonResponse({
            "error": False,

            "data": {
                "order_id": order.id,

                "order_number": order.order_number,

                "status": order.status,

                "payment_status": (
                    order.payment_status
                ),

                "total_price": float(
                    order.total_price
                ),

                "gst": float(order.gst),

                "customer": customer.name,

                "table": (
                    table.table_number
                    if table else None
                ),

                "new_items_added": processed_items
            }
        })

    except Exception as e:

        return JsonResponse({
            "error": True,
            "details": str(e)
        }, status=500)








# def place_order(request, outlet_id):
#     try:
#         data = request.data

#         customer_data = data.get("customer")
#         items_data = data.get("items")
#         table_id = data.get("table_id")
#         is_draft = data.get("is_draft", False)

#         # 🔥 AUTO ORDER NUMBER
#         order_number = generate_order_number()

#         # Customer
#         customer, _ = Customer.objects.get_or_create(
#             name=customer_data.get("name"),
#             phone_number=customer_data.get("phone_number")
#         )

#         is_takeaway = not bool(table_id)
#         kot_enabled = has_kot_access(request.user)

#         # 🔥 STATUS DECISION
#         if is_draft:
#             order_status = "draft"
#             payment_required = False

#         elif is_takeaway:
#             # 🔥 Takeaway → payment first
#             order_status = "payment_pending"
#             payment_required = True

#         else:
#             # 🔥 Dine-in + send to KOT
#             order_status = "pending"   # goes to KOT
#             payment_required = False

#         # Create Order
#         order = Order.objects.create(
#             outlet_id=outlet_id,
#             order_number=order_number,
#             total_price=Decimal("0.00"),
#             gst=Decimal("0.00"),
#             status=order_status,
#             order_date=localtime(timezone.now()),
#             payment_status="pending"
#         )

#         customer.order = order
#         customer.save()

#         # Table Handling
#         table = None
#         if table_id:
#             table = Table.objects.get(id=table_id)
#             table.current_order = order
#             table.status = "running"
#             table.save()

#             order.table = table
#             order.save()

#         total_price = Decimal("0.00")
#         total_gst = Decimal("0.00")
#         processed_items = []

#         # Items Processing
#         for item_data in items_data:
#             product_id = item_data.get("product")
#             variant_id = item_data.get("product_variant")
#             quantity = item_data.get("quantity")

#             if product_id:
#                 product = Product.objects.get(id=product_id)
#                 price = product.price
#                 gst = product.gst_percentage or Decimal("0.00")
#                 is_gst_inclusive = product.is_gst_inclusive
#                 variant = None
#             else:
#                 variant = ProductVariant.objects.get(id=variant_id)
#                 product = variant.product
#                 price = variant.price
#                 gst = product.gst_percentage or Decimal("0.00")
#                 is_gst_inclusive = product.is_gst_inclusive

#             total_item_price = price * quantity

#             if is_gst_inclusive:
#                 rate_excl = price / (1 + gst / Decimal("100"))
#                 gst_amount = total_item_price - (rate_excl * quantity)
#             else:
#                 gst_amount = (gst / Decimal("100")) * total_item_price

#             total_item_price_final = (
#                 total_item_price if is_gst_inclusive else total_item_price + gst_amount
#             )
            
#             # 🔥 Item status logic
#             if is_draft:
#                 item_status = "pending"
#             elif is_takeaway:
#                 item_status = "pending"   # will process after payment
#             else:
#                 item_status = "pending"   # goes to KOT

#             OrderItem.objects.create(
#                 order=order,
#                 product=product if product_id else None,
#                 product_variant=variant,
#                 quantity=quantity,
#                 price=price,
#                 total_price=total_item_price_final,
#                 gst=gst_amount,
#                 status = item_status
                
#             )

#             processed_items.append({
#                 "product_name": product.name,
#                 "variant_name": variant.name if variant else None,
#                 "quantity": quantity,
#                 "price": round(price, 2),
#                 "gst": round(gst_amount, 2),
#             })

#             total_price += total_item_price_final
#             total_gst += gst_amount

#         # Update order totals
#         order.total_price = total_price
#         order.gst = total_gst
#         order.save()

#         cgst = total_gst / 2
#         sgst = total_gst / 2
#         subtotal = total_price - total_gst

#         # 🔥 PINELABS INTEGRATION (ADDED)
#         if payment_required:
#             payload = {
#                 "TransactionNumber": order.order_number,
#                 "SequenceNumber": 1,
#                 "AllowedPaymentMode": "1|10",
#                 "Amount": int(total_price * 100),
#                 "UserID": "SYSTEM",
#                 "MerchantID": settings.PINELABS_MERCHANT_ID,
#                 "SecurityToken": settings.PINELABS_SECURITY_TOKEN,
#                 "ClientId": settings.PINELABS_CLIENT_ID,
#                 "StoreId": settings.PINELABS_STORE_ID,
#                 "AutoCancelDurationInMinutes": settings.PINELABS_AUTO_CANCEL_MINUTES,
#                 "PaperPOSID": settings.PINELABS_TERMINAL_ID,
#                 "PaperPOSTxnOptionToDisplay": 2,
#                 "PaperPOSTxnIdentifier": 2,
#             }

#             res = requests.post(
#                 f"{settings.PINELABS_BASE_URL}/UploadBilledTransaction",
#                 json=payload
#             )

#             pine_response = res.json()

#             if pine_response.get("ResponseCode") == "0":
#                 order.plutus_transaction_reference_id = pine_response.get("PlutusTransactionReferenceID")
#                 order.payment_status = "initiated"
#                 order.pine_response = pine_response
#                 order.save()
#             else:
#                 order.payment_status = "failed"
#                 order.pine_response = pine_response
#                 order.save()

#                 return JsonResponse({
#                     "error": True,
#                     "details": "Payment initiation failed",
#                     "pine_response": pine_response
#                 }, status=400)
#         else:
#             order.payment_status = "not_required"
#             order.save()

#         # 🔥 ORIGINAL RESPONSE (UNCHANGED)
#         response_data = {
#             "order_id": order.id,
#             "order_number": order.order_number,
#             "status": order.status,
#             "total_price": round(total_price, 2),
#             "gst": round(total_gst, 2),
#             "cgst": round(cgst, 2),
#             "sgst": round(sgst, 2),
#             "subtotal": round(subtotal, 2),
#             "customer": {
#                 "name": customer.name,
#                 "phone_number": customer.phone_number,
#             },
#             "items": processed_items,
#             "table": table.table_number if table else None,
#             "formatted_date": order.order_date.strftime("%d-%m-%Y %I:%M %p"),
#             "kot_enabled": kot_enabled,
#         }

#         bill_html = render_to_string("bill.html", response_data)

#         return JsonResponse({
#             "error": False,
#             "data": response_data,
#             "bill_template": bill_html,

#             # 🔥 ONLY ADDITION (SAFE)
#             "payment": {
#                 "required": payment_required,
#                 "status": order.payment_status,
#                 "plutus_transaction_reference_id": order.plutus_transaction_reference_id,
#                 "transaction_number": order.order_number,
#             }
#         })

#     except Exception as e:
#         return JsonResponse(
#             {"error": True, "details": str(e)},
#             status=500
#         )









# def place_order(request, outlet_id, order_number):
#     try:
#         data = request.data

#         customer_data = data.get("customer")
#         items_data = data.get("items")
#         table_id = data.get("table_id")   # 👈 NEW
#         is_draft = data.get("is_draft", False)  # 👈 NEW

#         # Customer
#         customer, _ = Customer.objects.get_or_create(
#             name=customer_data.get("name"),
#             phone_number=customer_data.get("phone_number")
#         )

#         # 🔥 Determine order status
#         if table_id:
#             if is_draft:
#                 order_status = "draft"
#             else:
#                 order_status = "confirmed"
#         else:
#             order_status = "confirmed"  # takeaway

#         # Create Order
#         order = Order.objects.create(
#             outlet_id=outlet_id,
#             order_number=order_number,
#             total_price=Decimal("0.00"),
#             gst=Decimal("0.00"),
#             status=order_status,
#             order_date=localtime(timezone.now()),
#         )

#         customer.order = order
#         customer.save()

#         # 🔥 Table Handling
#         table = None
#         if table_id:
#             table = Table.objects.get(id=table_id)

#             table.current_order = order

#             # Draft → keep table empty
#             if is_draft:
#                 table.status = "running"
#             else:
#                 table.status = "running"

#             table.save()

#             order.table = table
#             order.save()

#         total_price = Decimal("0.00")
#         total_gst = Decimal("0.00")
#         processed_items = []

#         # 🔥 Items Processing
#         for item_data in items_data:
#             product_id = item_data.get("product")
#             variant_id = item_data.get("product_variant")
#             quantity = item_data.get("quantity")

#             if product_id:
#                 product = Product.objects.get(id=product_id)
#                 price = product.price
#                 gst = product.gst_percentage or Decimal("0.00")
#                 is_gst_inclusive = product.is_gst_inclusive
#                 variant = None
#             elif variant_id:
#                 variant = ProductVariant.objects.get(id=variant_id)
#                 product = variant.product
#                 price = variant.price
#                 gst = product.gst_percentage or Decimal("0.00")
#                 is_gst_inclusive = product.is_gst_inclusive
#             else:
#                 return JsonResponse(
#                     {"error": True, "details": "Product or variant required"},
#                     status=400
#                 )

#             total_item_price = price * quantity

#             if is_gst_inclusive:
#                 rate_excl_gst = price / (1 + gst / Decimal("100"))
#                 gst_amount = total_item_price - (rate_excl_gst * quantity)
#             else:
#                 gst_amount = (gst / Decimal("100")) * total_item_price

#             total_item_price_final = (
#                 total_item_price if is_gst_inclusive else total_item_price + gst_amount
#             )

#             OrderItem.objects.create(
#                 order=order,
#                 product=product if product_id else None,
#                 product_variant=variant,
#                 quantity=quantity,
#                 price=price,
#                 total_price=total_item_price_final,
#                 gst=gst_amount,
#                 status="processing"  # 👈 default
#             )

#             processed_items.append({
#                 "product_name": product.name,
#                 "variant_name": variant.name if variant else None,
#                 "quantity": quantity,
#                 "price": round(price, 2),
#                 "gst": round(gst_amount, 2),
#             })

#             total_price += total_item_price_final
#             total_gst += gst_amount

#         # Update order totals
#         order.total_price = total_price
#         order.gst = total_gst
#         order.save()

#         cgst = total_gst / 2
#         sgst = total_gst / 2
#         subtotal = total_price - total_gst

#         response_data = {
#             "order_id": order.id,
#             "order_number": order.order_number,
#             "status": order.status,
#             "total_price": round(total_price, 2),
#             "gst": round(total_gst, 2),
#             "cgst": round(cgst, 2),
#             "sgst": round(sgst, 2),
#             "subtotal": round(subtotal, 2),
#             "customer": {
#                 "name": customer.name,
#                 "phone_number": customer.phone_number,
#             },
#             "items": processed_items,
#             "table": table.table_number if table else None,
#             "formatted_date": order.order_date.strftime("%d-%m-%Y %I:%M %p"),
#         }

#         # 🔥 Render bill HTML as string
#         bill_html = render_to_string("bill.html", response_data)

#         return JsonResponse({
#             "error": False,
#             "data": response_data,
#             "bill_template": bill_html  # 👈 FULL HTML
#         })

#     except Exception as e:
#         return JsonResponse(
#             {"error": True, "details": str(e)},
#             status=500
#         )










# def place_order(request, outlet_id,order_number):
#     try:
#         data = request.data


#         customer_data = data.get("customer")
#         items_data = data.get("items")

#         # Customer lookup / create
#         customer, _ = Customer.objects.get_or_create(
#             name=customer_data.get("name"),
#             phone_number=customer_data.get("phone_number")
#         )

#         # ✅ Use existing order number
#         order = Order.objects.create(
#             outlet_id=outlet_id,
#             order_number=order_number,
#             total_price=Decimal("0.00"),
#             gst=Decimal("0.00"),
#             status="PENDING",
#             order_date=localtime(timezone.now()),
#             address=data.get("address", ""),
#             mode=data.get("mode", ""),
#         )

#         customer.order = order
#         customer.save()

#         total_price = Decimal("0.00")
#         total_gst = Decimal("0.00")
#         processed_items = []

#         for item_data in items_data:
#             product_id = item_data.get("product")
#             variant_id = item_data.get("product_variant")
#             quantity = item_data.get("quantity")

#             if product_id:
#                 product = Product.objects.get(id=product_id)
#                 price = product.price
#                 gst = product.gst_percentage
#                 is_gst_inclusive = product.is_gst_inclusive
#                 variant = None
#             elif variant_id:
#                 variant = ProductVariant.objects.get(id=variant_id)
#                 product = variant.product
#                 price = variant.price
#                 gst = product.gst_percentage
#                 is_gst_inclusive = product.is_gst_inclusive
#             else:
#                 return JsonResponse(
#                     {"error": True, "details": "Product or variant required"},
#                     status=400
#                 )

#             total_item_price = price * quantity

#             if is_gst_inclusive:
#                 rate_excl_gst = price / (1 + gst / Decimal("100"))
#                 gst_amount = total_item_price - (rate_excl_gst * quantity)
#             else:
#                 gst_amount = (gst / Decimal("100")) * total_item_price

#             total_item_price_final = (
#                 total_item_price if is_gst_inclusive else total_item_price + gst_amount
#             )

#             OrderItem.objects.create(
#                 order=order,
#                 product=product if product_id else None,
#                 product_variant=variant,
#                 quantity=quantity,
#                 price=price,
#                 total_price=total_item_price_final,
#                 gst=gst_amount,
#             )

#             processed_items.append({
#                 "product_name": product.name,
#                 "variant_name": variant.name if variant else None,
#                 "quantity": quantity,
#                 "price": round(price, 2),
#                 "gst": round(gst_amount, 2),
#             })

#             total_price += total_item_price_final
#             total_gst += gst_amount

#         order.total_price = total_price
#         order.gst = total_gst
#         order.save()

#         cgst = total_gst / 2
#         sgst = total_gst / 2
#         subtotal = total_price - total_gst

#         response_data = OrderSerializer(order).data
#         response_data.update({
#             "subtotal": round(subtotal, 2),
#             "cgst": round(cgst, 2),
#             "sgst": round(sgst, 2),
#             "customer": {
#                 "name": customer.name,
#                 "phone_number": customer.phone_number,
#             },
#             "items": processed_items,
#             "formatted_date": order.order_date.strftime("%d-%m-%Y %I:%M %p"),
#         })

#         return render(request, "bill.html", response_data)

#     except Exception as e:
#         return JsonResponse(
#             {"error": True, "details": str(e)},
#             status=500
#         )











@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def print_kot(request, order_number):
    
    # Fetch order using order number
    order = get_object_or_404(
        Order.objects.select_related('outlet__company').prefetch_related('items__product', 'items__product_variant'),
        order_number=order_number
    )

    if not order.outlet.company.has_kot_bill:
        return Response(
            {
                "error": True,
                "code": "KOT_BILL_DISABLED",
                "message": "KOT bill is not enabled for this company."
            },
            status=status.HTTP_403_FORBIDDEN
        )

    items = order.items.all()

    context = {
        "order_number": order.order_number,
        "order_date": date_format(
            order.order_date,
            "Y-m-d H:i"
        ),
        "table_number": (
            order.table_number.table_number
            if order.table_number else None
        ),
        "note": order.note,

        "items": [
            {
                "product_name": (
                    item.product.name
                    if item.product else None
                ),
                "variant_name": (
                    item.product_variant.name
                    if item.product_variant else None
                ),
                "quantity": item.quantity,
                "status": item.status
            }
            for item in items
        ],
    }

    return render(
        request,
        "kot.html",
        context
    )














@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def orders_past_three_hours(request, outlet_id):
    try:
        # Fetch all orders for outlet
        orders = Order.objects.filter(
            outlet_id=outlet_id
        ).order_by('-order_date')

        # Pagination
        paginator = PageNumberPagination()
        paginator.page_size = 10
        result_page = paginator.paginate_queryset(orders, request)

        total_orders = orders.count()
        total_pages = paginator.page.paginator.num_pages
        current_page = paginator.page.number
        orders_on_current_page = len(result_page)

        response_data = {
            "error": False,
            "details": "Orders fetched successfully",
            "current_page": current_page,
            "total_orders": total_orders,
            "orders_on_current_page": orders_on_current_page,
            "total_pages": total_pages,
            "next_page_url": paginator.get_next_link(),
            "previous_page_url": paginator.get_previous_link(),
            "orders": [
                {
                    "order_id": order.id,
                    "order_number": order.order_number,
                    "order_date": order.order_date,
                    "total_price": str(order.total_price),
                    "gst": str(order.gst),
                    "status": order.status,
                    "payment_status": order.payment_status,
                    "mode": order.mode,
                    "table_number": (
                        order.table_number.table_number
                        if order.table_number else None
                    )
                }
                for order in result_page
            ]
        }

        return Response(response_data, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({
            "error": True,
            "details": f"An error occurred: {str(e)}"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)









@swagger_auto_schema(
    method='get',
    manual_parameters=[
        openapi.Parameter('order_number', openapi.IN_QUERY, description="Order number to fetch the details of the order", type=openapi.TYPE_STRING)
    ],
    responses={
        200: openapi.Response(
            description="Order fetched successfully",
            schema=OrderSerializer
        ),
        400: openapi.Response(
            description="Bad Request, missing order number",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    'details': openapi.Schema(type=openapi.TYPE_STRING),
                }
            ),
        ),
        404: openapi.Response(
            description="Order not found",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    'details': openapi.Schema(type=openapi.TYPE_STRING),
                }
            ),
        ),
        500: openapi.Response(
            description="Internal server error",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    'details': openapi.Schema(type=openapi.TYPE_STRING),
                }
            ),
        ),
    }
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def order_details(request, outlet_id):
    order_number = request.query_params.get('order_number')

    if not order_number:
        return Response({
            "error": True,
            "details": "Order number is required"
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        # Get the order based on outlet_id and order_number
        order = Order.objects.filter(outlet_id=outlet_id, order_number=order_number).first()

        if not order:
            return Response({
                "error": True,
                "details": "Order not found"
            }, status=status.HTTP_404_NOT_FOUND)

        # Get the customer associated with the order
        customer = order.customers.first()  # Assuming an Order has a related Customer

        # Serialize the order and its items
        items = [
            {
                "product_name": item.product.name if item.product else None,
                "product_variant_name": item.product_variant.name if item.product_variant else None,
                "quantity": item.quantity,
                "price": str(item.price),
                "total_price": str(item.total_price),
                "gst": str(item.gst),
            }
            for item in order.items.all()
        ]

        # Prepare customer details
        customer_details = {
            "name": customer.name if customer else None,
            "phone_number": customer.phone_number if customer else None,
        }

        # Build the response data
        response_data = {
            "error": False,
            "details": "Order fetched successfully",
            "order": {
                "order_number": order.order_number,
                "order_date": order.order_date,
                "total_price": str(order.total_price),
                "gst": str(order.gst),
                "status": order.status,
                "mode": order.mode,
                "address": order.address,
                "items": items,
                "customer": customer_details,
            },
        }

        return Response(response_data, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({
            "error": True,
            "details": f"An error occurred: {str(e)}"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)











@swagger_auto_schema(
    method='post',
    request_body=StockRequestSerializer,
    responses={
        201: 'Stock request created successfully',
        400: 'Invalid data'
    }
)
@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def create_stock_request(request, outlet_id):
    try:
        # Ensure outlet exists
        outlet = Outlet.objects.get(id=outlet_id)

        # Set the default status to 'PENDING' and add outlet ID to request data
        request.data['status'] = 'PENDING'
        request.data['outlet'] = outlet.id

        # Check if products and/or variants are provided
        products = request.data.get('products')  # Expecting a list of product IDs
        variants = request.data.get('variants')  # Expecting a list of variant IDs

        if not products and not variants:
            return Response({
                "error": True,
                "details": "At least one product or product variant must be provided."
            }, status=status.HTTP_400_BAD_REQUEST)

        stock_requests = []
        if products:
            for product_id in products:
                stock_request = StockRequest(
                    product_id=product_id,
                    outlet=outlet
                )
                stock_requests.append(stock_request)

        if variants:
            for variant_id in variants:
                stock_request = StockRequest(
                    product_variant_id=variant_id,
                    outlet=outlet
                )
                stock_requests.append(stock_request)

        if stock_requests:
            StockRequest.objects.bulk_create(stock_requests)
            serializer = StockRequestSerializer(stock_requests, many=True)
            return Response({
                "error": False,
                "details": "Stock requests created successfully",
                "stock_requests": serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            "error": True,
            "details": "Failed to create stock requests"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    except Outlet.DoesNotExist:
        return Response({
            "error": True,
            "details": f"Outlet with ID {outlet_id} not found"
        }, status=status.HTTP_404_NOT_FOUND)

    except Exception as e:
        return Response({
            "error": True,
            "details": f"An error occurred: {str(e)}"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)










# {
#   "product_ids": [1, 2],
#   "product_variant_ids": [10, 11]
# }



@swagger_auto_schema(
    method='post',
    operation_description="Mark products and/or product variants as stock out for a specific outlet.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'product_ids': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_INTEGER),
                description="List of product IDs to mark as stock out."
            ),
            'product_variant_ids': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_INTEGER),
                description="List of product variant IDs to mark as stock out."
            ),
        },
        required=[],
        example={
            "product_ids": [1, 2],
            "product_variant_ids": [10, 11]
        }
    ),
    responses={
        200: openapi.Response(
            description="Stock out status updated successfully.",
            examples={
                "application/json": {
                    "error": False,
                    "details": "Stock out status updated successfully."
                }
            }
        ),
        400: openapi.Response(
            description="Bad Request",
            examples={
                "application/json": {
                    "error": True,
                    "details": "Please provide either product_ids or product_variant_ids."
                }
            }
        ),
        500: openapi.Response(
            description="Internal Server Error",
            examples={
                "application/json": {
                    "error": True,
                    "details": "An error occurred: ..."
                }
            }
        ),
    }
)
@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def mark_items_stock_out(request, outlet_id):
    try:
        product_ids = request.data.get("product_ids", [])
        variant_ids = request.data.get("product_variant_ids", [])

        if not product_ids and not variant_ids:
            return Response({
                "error": True,
                "details": "Please provide either product_ids or product_variant_ids."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Mark products and their variants as stock out
        if product_ids:
            products = Product.objects.filter(id__in=product_ids, outlet_id=outlet_id)
            product_variants = ProductVariant.objects.filter(product__in=products)

            products.update(is_stock_out=True)
            product_variants.update(is_stock_out=True)

        # Mark variants as stock out only if their parent product is not already included
        if variant_ids:
            variants = ProductVariant.objects.filter(
                id__in=variant_ids,
                product__outlet_id=outlet_id
            ).exclude(product_id__in=product_ids)
            variants.update(is_stock_out=True)

        return Response({
            "error": False,
            "details": "Items Marked as Stocked Out successfully."
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({
            "error": True,
            "details": f"An error occurred: {str(e)}"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)







# @api_view(['POST']) 
# @permission_classes([IsCompanyStaff])
# def send_order_notification(request):
#     registration_token = "fQVyajuyEYi_ZHPHEdR3se:APA91bEeDQbun4AVsH2Dm1axS2LwGpt2WFLql6NjBzrfCY8KnYRdmmJDQzHU3LpBiG_rsUX9fgV2OoxFBcmC9RHyAIiedz2GAvAKxGdDiiQWOpNUr2_8ggA"
    
#     try:
#         message = messaging.Message(
#             notification=messaging.Notification(
#                 title="Order Recieved",
#                 body="New Order Alert",
#             ),
#             token=registration_token,
#         )

#         response = messaging.send(message)
#         return Response(
#             {
#                 "error": False,
#                 "detail": "Message sent successfully",
#                 "response": response
#             },
#             status=status.HTTP_200_OK,
#         )

#     except Exception as e:
#         return Response(
#             {
#                 "error": True,
#                 "detail": str(e)
#             },
#             status=status.HTTP_500_INTERNAL_SERVER_ERROR,
#         )

@swagger_auto_schema(
    method="post",
    operation_description=(
        "Legacy card machine initiation endpoint. New apps should use the Pine Labs section."
    ),
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["amount"],
        properties={
            "amount": openapi.Schema(type=openapi.TYPE_NUMBER, description="Amount in rupees (positive number)"),
            "outlet_id": openapi.Schema(type=openapi.TYPE_INTEGER, description="Optional outlet ID belonging to the user's company"),
        },
    ),
    responses={
        200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "error": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "detail": openapi.Schema(type=openapi.TYPE_STRING),
                "order_number": openapi.Schema(type=openapi.TYPE_STRING),
                "gateway_response": openapi.Schema(type=openapi.TYPE_OBJECT),
            },
        ),
        400: "Bad request (missing or invalid amount).",
        403: "Outlet not found for user's company.",
        404: "User or outlet not found.",
        500: "Plutus API or configuration error.",
    },
)
@api_view(["POST"])
@permission_classes([IsCompanyStaff])
def upload_billed_transaction(request, user_id):
    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return Response(
            {"error": True, "detail": "User not found."},
            status=status.HTTP_404_NOT_FOUND
        )

    raw_amount = request.data.get("amount")
    if raw_amount is None or raw_amount == "":
        return Response(
            {"error": True, "detail": "Amount is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    from decimal import Decimal, InvalidOperation
    try:
        amount_dec = Decimal(str(raw_amount))
        if amount_dec <= 0:
            raise ValueError("Amount must be positive")
    except (InvalidOperation, ValueError):
        return Response(
            {"error": True, "detail": "Amount must be a positive number."},
            status=status.HTTP_400_BAD_REQUEST
        )

    from userauth.security import get_user_company
    from pinelabsapi.services import (
        PineLabsConfigError,
        PineLabsRequestError,
        initiate_pinelabs_transaction,
    )

    company = get_user_company(user)
    outlet_id = request.data.get("outlet_id")
    if outlet_id is not None and outlet_id != "":
        outlet = Outlet.objects.filter(id=outlet_id, company=company).first() if company else None
        if not outlet:
            return Response(
                {"error": True, "detail": "Outlet not found for user's company."},
                status=status.HTTP_403_FORBIDDEN
            )
    else:
        outlet = Outlet.objects.filter(company=company).first() if company else None
        if not outlet:
            return Response(
                {"error": True, "detail": "Outlet not found for user."},
                status=status.HTTP_404_NOT_FOUND
            )

    order_number = generate_order_number()
    try:
        txn = initiate_pinelabs_transaction(
            outlet=outlet,
            amount=amount_dec,
            payment_mode="card",
            transaction_number=order_number,
            initiated_by=user,
            user_id_override=user.username,
        )
    except (PineLabsConfigError, PineLabsRequestError) as e:
        return Response(
            {"error": True, "detail": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    return Response(
        {
            "error": False,
            "detail": "Transaction initiated",
            "order_number": order_number,
            "gateway_response": txn.raw_response,
        },
        status=status.HTTP_200_OK
    )










@swagger_auto_schema(
    method="post",
    operation_description=(
        "Legacy endpoint to check the status of a Plutus transaction using its PlutusTransactionReferenceID. "
        "New apps should use the Pine Labs section."
    ),
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["transaction_id"],
        properties={
            "transaction_id": openapi.Schema(type=openapi.TYPE_INTEGER, description="Plutus Transaction Reference ID"),
        },
    ),
    responses={
        200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "error": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "status": openapi.Schema(type=openapi.TYPE_OBJECT),
            },
        ),
        400: "Bad request (missing transaction_id).",
        404: "User or outlet not found.",
        500: "Plutus API error.",
    },
)
@api_view(["POST"])
@permission_classes([IsCompanyStaff])
def get_transaction_status(request, user_id):
    # 🔹 Fetch user
    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return Response({"error": True, "detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    # 🔹 Transaction ID required
    transaction_id = request.data.get("transaction_id")
    if not transaction_id:
        return Response({"error": True, "detail": "transaction_id is required."}, status=status.HTTP_400_BAD_REQUEST)

    from userauth.security import get_user_company
    from pinelabsapi.models import PineLabsTransaction
    from pinelabsapi.services import (
        PineLabsConfigError,
        PineLabsRequestError,
        raw_pinelabs_status_check,
    )

    company = get_user_company(user)
    txn_record = (
        PineLabsTransaction.objects.select_related("outlet")
        .filter(plutus_reference_id=str(transaction_id), outlet__company=company)
        .order_by("-created_at", "-id")
        .first()
        if company
        else None
    )
    outlet = txn_record.outlet if txn_record else (Outlet.objects.filter(company=company).first() if company else None)
    if not outlet:
        return Response({"error": True, "detail": "Outlet not found for user."}, status=status.HTTP_404_NOT_FOUND)

    try:
        response_data, status_code = raw_pinelabs_status_check(outlet, transaction_id, user_id_override=user.username)
    except (PineLabsConfigError, PineLabsRequestError) as e:
        return Response({"error": True, "detail": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return Response({"error": False, "status": response_data}, status=status_code)










@swagger_auto_schema(
    method="post",
    operation_description=(
        "Legacy endpoint to cancel a billed transaction in Plutus API. "
        "New apps should use the Pine Labs section."
    ),
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["transaction_id", "amount"],
        properties={
            "transaction_id": openapi.Schema(type=openapi.TYPE_INTEGER, description="PlutusTransactionReferenceID of the transaction to cancel."),
            "amount": openapi.Schema(type=openapi.TYPE_NUMBER, format="float", description="Amount of the transaction being cancelled."),
        },
    ),
    responses={
        200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "error": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "status": openapi.Schema(type=openapi.TYPE_OBJECT),
            },
        ),
        400: "Bad request (missing required fields).",
        404: "User or outlet not found.",
        500: "Plutus API error.",
    },
)
@api_view(["POST"])
@permission_classes([IsCompanyStaff])
def cancel_transaction(request, user_id):
    # 🔹 Fetch user
    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return Response({"error": True, "detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    # 🔹 Validate request body
    transaction_id = request.data.get("transaction_id")
    amount = request.data.get("amount")

    if not transaction_id or not amount:
        return Response(
            {"error": True, "detail": "transaction_id and amount are required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    from userauth.security import get_user_company
    from pinelabsapi.models import PineLabsTransaction
    from pinelabsapi.services import (
        PineLabsConfigError,
        PineLabsRequestError,
        raw_pinelabs_cancel,
    )

    company = get_user_company(user)
    txn_record = (
        PineLabsTransaction.objects.select_related("outlet")
        .filter(plutus_reference_id=str(transaction_id), outlet__company=company)
        .order_by("-created_at", "-id")
        .first()
        if company
        else None
    )
    outlet = txn_record.outlet if txn_record else (Outlet.objects.filter(company=company).first() if company else None)
    if not outlet:
        return Response({"error": True, "detail": "Outlet not found for user."}, status=status.HTTP_404_NOT_FOUND)

    try:
        response_data, status_code = raw_pinelabs_cancel(outlet, transaction_id, amount, user_id_override=user.username)
    except (PineLabsConfigError, PineLabsRequestError) as e:
        return Response({"error": True, "detail": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return Response({"error": False, "status": response_data}, status=status_code)







@swagger_auto_schema(
    method='get',
    operation_description="Get all tables of an outlet",
    manual_parameters=[
        openapi.Parameter(
            'outlet_id',
            openapi.IN_PATH,
            description="Outlet ID",
            type=openapi.TYPE_INTEGER
        )
    ],
    responses={200: TableSerializer(many=True)}
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def get_tables_by_outlet(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)

    tables = Table.objects.filter(outlet=outlet).select_related('current_order')

    serializer = TableSerializer(tables, many=True)

    return Response({
        "error": False,
        "data": serializer.data
    }, status=status.HTTP_200_OK)






@swagger_auto_schema(
    method='patch',
    operation_description="Update table status",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['status'],
        properties={
            'status': openapi.Schema(
                type=openapi.TYPE_STRING,
                enum=['empty', 'running', 'printing', 'paid', 'running_kot'],
                description="New table status"
            )
        }
    ),
    responses={
        200: openapi.Response(
            description="Table status updated successfully",
            examples={
                "application/json": {
                    "error": False,
                    "message": "Table status updated",
                    "data": {
                        "table_id": 1,
                        "table_number": 5,
                        "status": "running"
                    }
                }
            }
        ),
        400: openapi.Response(description="Invalid status"),
        404: openapi.Response(description="Table not found"),
    }
)
@api_view(['PATCH'])
@permission_classes([IsCompanyStaff])
def update_table_status(request, table_id):

    try:

        table = Table.objects.get(id=table_id)

    except Table.DoesNotExist:

        return Response({
            "error": True,
            "message": "Table not found"
        }, status=404)

    new_status = request.data.get("status")

    if not new_status:

        return Response({
            "error": True,
            "message": "Status is required"
        }, status=400)

    # -----------------------------------------
    # UPDATE TABLE STATUS
    # -----------------------------------------
    if new_status == "empty":
        from v1.order_status import clear_table_atomic
        table = clear_table_atomic(table)
    else:
        table.status = new_status
        table.save()

    return Response({
        "error": False,
        "message": "Table status updated successfully",

        "table": {
            "table_id": table.id,
            "table_number": table.table_number,
            "status": table.status
        }
    }, status=200)








@swagger_auto_schema(
    method='post',
    operation_description="Add a new expense",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['title', 'amount'],
        properties={
            'title': openapi.Schema(type=openapi.TYPE_STRING),
            'description': openapi.Schema(type=openapi.TYPE_STRING),
            'amount': openapi.Schema(type=openapi.TYPE_NUMBER),
        }
    ),
    responses={
        201: openapi.Response(
            description="Expense created successfully",
            schema=ExpenseSerializer
        ),
        400: openapi.Response(description="Invalid data")
    }
)
@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def add_expense(request, outlet_id):
    try:
        outlet = get_object_or_404(Outlet, id=outlet_id)

        serializer = ExpenseSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(outlet=outlet)

            return Response({
                "error": False,
                "message": "Expense added successfully",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            "error": True,
            "details": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        return Response({
            "error": True,
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)








@swagger_auto_schema(
    method='get',
    operation_description="Get all expenses of an outlet",
    responses={
        200: openapi.Response(
            description="List of expenses",
            schema=ExpenseSerializer(many=True)
        )
    }
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def get_expenses(request, outlet_id):
    try:
        outlet = get_object_or_404(Outlet, id=outlet_id)

        expenses = Expense.objects.filter(outlet=outlet).order_by('-expense_date')

        serializer = ExpenseSerializer(expenses, many=True)

        return Response({
            "error": False,
            "data": serializer.data
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({
            "error": True,
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



@swagger_auto_schema(
    method='post',
    operation_description="Add items to existing order and generate KOT",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['items'],
        properties={
            'items': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'product': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'product_variant': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'quantity': openapi.Schema(type=openapi.TYPE_INTEGER),
                    }
                )
            )
        }
    ),
    responses={200: openapi.Response(description="Items added + KOT created")}
)
@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def add_items_to_order(request, order_id):
    try:
        from v1.order_status import CLOSED_STATUSES, STATUS_CANCELLED, STATUS_REFUNDED, STATUS_REJECTED

        order = Order.objects.select_related("table_number__current_order").get(id=order_id)
        table = order.table_number

        if order.status in (STATUS_CANCELLED, STATUS_REJECTED, STATUS_REFUNDED):
            return Response(
                {
                    "error": True,
                    "code": "ORDER_NOT_ACTIVE",
                    "message": "This order is no longer active. Please create a new order.",
                },
                status=400,
            )

        if table is None and order.payment_status == "success":
            return Response(
                {
                    "error": True,
                    "code": "ORDER_ALREADY_PAID",
                    "message": "This takeaway order is already paid. Please create a new order for the extra items.",
                },
                status=400,
            )

        if table and table.current_order and table.current_order_id != order.id and table.current_order.status not in CLOSED_STATUSES:
            return Response(
                {"error": True, "message": "This table already has another open order."},
                status=400,
            )

        from pinelabsapi.models import PineLabsTransaction
        if PineLabsTransaction.objects.filter(order=order, status="initiated").exists():
            return Response(
                {
                    "error": True,
                    "code": "PAYMENT_IN_PROGRESS",
                    "message": "Payment is in progress on the card machine. Please wait or cancel it first.",
                },
                status=400,
            )

        # 🔥 If already completed/ready/payment_pending/settled → reopen
        if order.status in ("settled", "completed", "ready", "payment_pending"):
            order.status = "processing"
            order.save()

        items_data = request.data.get("items")
        gst_enabled = order.outlet.company.gst_enabled
        from v1.order_helpers import calculate_item_totals

        kot_items = []
        total_price = order.total_price
        total_gst = order.gst

        for item in items_data:
            product = None
            variant = None

            if item.get("product"):
                product = Product.objects.get(id=item["product"])
                price = product.price
                gst = product.gst_percentage or Decimal("0.00")
                is_gst_inclusive = product.is_gst_inclusive
            else:
                variant = ProductVariant.objects.get(id=item["product_variant"])
                product = variant.product
                price = variant.price
                gst = product.gst_percentage or Decimal("0.00")
                is_gst_inclusive = product.is_gst_inclusive

            quantity = item["quantity"]

            gst_amount, final_price = calculate_item_totals(
                price, quantity, gst, is_gst_inclusive, gst_enabled
            )

            OrderItem.objects.create(
                order=order,
                product=product if item.get("product") else None,
                product_variant=variant,
                quantity=quantity,
                price=price,
                total_price=final_price,
                gst=gst_amount,
                status="processing"
            )

            kot_items.append({
                "product_id": product.id,
                "product_name": product.name,
                "quantity": quantity
            })

            total_price += final_price
            total_gst += gst_amount

        order.total_price = total_price
        order.gst = total_gst
        order.save()

        # 🔥 Create KOT
        kot_count = KOT.objects.filter(order=order).count() + 1

        kot = KOT.objects.create(
            table=table,
            order=order,
            kot_number=kot_count,
            items=kot_items
        )

        # Update table status
        if table:
            if not table.current_order or table.current_order.status in CLOSED_STATUSES:
                table.current_order = order
            table.status = "running_kot"
            table.save()

        return Response({
            "error": False,
            "message": "Items added and KOT created",
            "kot_number": kot.kot_number
        })

    except Exception as e:
        return Response({"error": True, "details": str(e)})
    
    
    
    




@swagger_auto_schema(
    method='get',
    operation_description="Get table details with all KOTs",
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def get_table_with_kot( request, outlet_id, table_id):

    try:

        # -----------------------------------------
        # FETCH TABLE OF SPECIFIC OUTLET
        # -----------------------------------------
        table = Table.objects.get(
            outlet_id=outlet_id,
            table_number=table_id
        )

        # -----------------------------------------
        # FETCH TEMPORARY KOTS
        # -----------------------------------------
        kots = KOT.objects.filter(
            table=table
        ).select_related(
            'order'
        ).order_by(
            'kot_number',
            'created_at'
        )

        kot_list = []

        for kot in kots:

            order = kot.order

            kot_list.append({

                "kot_id": kot.id,

                "kot_number": kot.kot_number,

                "order": {

                    "order_id": order.id,

                    "order_number": (
                        order.order_number
                    ),

                    "status": order.status,

                    "payment_status": (
                        order.payment_status
                    ),

                    "total_price": str(
                        order.total_price
                    ),

                    "gst": str(order.gst),

                    "created_at": (
                        order.order_date
                    ),

                    "updated_at": (
                        order.updated_at
                    ),
                },

                "items": kot.items,

                "kot_created_at": (
                    kot.created_at
                )
            })

        # -----------------------------------------
        # RESPONSE
        # -----------------------------------------
        return Response({

            "error": False,

            "table": {

                "table_id": table.id,

                "table_number": (
                    table.table_number
                ),

                "table_status": (
                    table.status
                ),

                "current_order": (

                    table.current_order.order_number

                    if table.current_order
                    else None
                )
            },

            "total_kots": len(kot_list),

            "kots": kot_list

        }, status=status.HTTP_200_OK)

    except Table.DoesNotExist:

        return Response({

            "error": True,

            "details": (
                "Table not found for this outlet"
            )

        }, status=status.HTTP_404_NOT_FOUND)

    except Exception as e:

        return Response({

            "error": True,

            "details": str(e)

        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        
        
        
        
# def get_table_with_kot(request, table_id):
#     try:
#         table = Table.objects.get(id=table_id)

#         # 🚫 Hide KOTs for specific statuses
#         if table.status in ['empty', 'pending_counter_confirmation']:
#             return Response({
#                 "table_number": table.table_number,
#                 "status": table.status,
#                 "kots": []  # no KOTs shown
#             })

#         kots = table.kots.all().order_by('kot_number')

#         kot_data = [
#             {
#                 "kot_number": kot.kot_number,
#                 "items": kot.items,
#                 "created_at": kot.created_at
#             }
#             for kot in kots
#         ]

#         return Response({
#             "table_number": table.table_number,
#             "status": table.status,
#             "kots": kot_data
#         })

#     except Table.DoesNotExist:
#         return Response({"error": True, "details": "Table not found"}, status=404)
#     except Exception as e:
#         return Response({"error": True, "details": str(e)}, status=500)
    
    






@swagger_auto_schema(
    method='patch',
    operation_description="Update single order item status",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['status'],
        properties={
            'status': openapi.Schema(
                type=openapi.TYPE_STRING,
                enum=['processing', 'rejected', 'ready_to_serve']
            )
        }
    ),
    responses={200: openapi.Response(description="Item status updated")}
)
@api_view(['PATCH'])
@permission_classes([IsCompanyStaff])
def update_order_item_status(request, item_id):
    try:
        item = get_object_or_404(OrderItem, id=item_id)
        new_status = request.data.get("status")

        valid_status = ['processing', 'rejected', 'ready_to_serve']

        if new_status not in valid_status:
            return Response({"error": True, "message": "Invalid status"}, status=400)

        item.status = new_status
        item.save()

        # 🔥 Sync order status
        from v1.order_status import KITCHEN_STATUSES, STATUS_PROCESSING, STATUS_READY, mark_kitchen_done
        order = item.order
        if order.status in KITCHEN_STATUSES:
            items = order.items.all()

            if all(i.status == 'ready_to_serve' for i in items):
                mark_kitchen_done(order, target_status=STATUS_READY)
            elif any(i.status == 'processing' for i in items):
                order.status = STATUS_PROCESSING

            order.save()

        return Response({
            "error": False,
            "message": "Item status updated",
            "data": {
                "item_id": item.id,
                "status": item.status
            }
        })

    except Exception as e:
        return Response({"error": True, "details": str(e)}, status=500)






@swagger_auto_schema(
    method='patch',
    operation_description="Bulk update order items status",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['items'],
        properties={
            'items': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'item_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'status': openapi.Schema(
                            type=openapi.TYPE_STRING,
                            enum=['processing', 'rejected', 'ready_to_serve']
                        )
                    }
                )
            )
        }
    ),
    responses={200: openapi.Response(description="Bulk update success")}
)
@api_view(['PATCH'])
@permission_classes([IsCompanyStaff])
def bulk_update_order_items(request):
    try:
        items_data = request.data.get("items", [])

        updated_items = []
        order_ids = set()

        for item in items_data:
            order_item = OrderItem.objects.get(id=item['item_id'])
            order_item.status = item['status']
            order_item.save()

            updated_items.append(order_item.id)
            order_ids.add(order_item.order.id)

        # 🔥 Sync each order
        from v1.order_status import KITCHEN_STATUSES, STATUS_PROCESSING, STATUS_READY, mark_kitchen_done
        for order_id in order_ids:
            order = Order.objects.get(id=order_id)
            if order.status not in KITCHEN_STATUSES:
                continue
            items = order.items.all()

            if all(i.status == 'ready_to_serve' for i in items):
                mark_kitchen_done(order, target_status=STATUS_READY)
            elif any(i.status == 'processing' for i in items):
                order.status = STATUS_PROCESSING

            order.save()

        return Response({
            "error": False,
            "message": "Bulk update successful",
            "updated_items": updated_items
        })

    except Exception as e:
        return Response({"error": True, "details": str(e)}, status=500)





@swagger_auto_schema(
    method='post',
    operation_description="Settle order with single or multiple payments",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['payments'],
        properties={
            'payments': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(
                    type=openapi.TYPE_OBJECT,
                    required=['amount', 'payment_mode'],
                    properties={
                        'amount': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'payment_mode': openapi.Schema(
                            type=openapi.TYPE_STRING,
                            enum=['upi', 'cash', 'card', 'coupon']
                        ),
                        'transaction_id': openapi.Schema(type=openapi.TYPE_STRING)
                    }
                )
            )
        }
    ),
    responses={200: openapi.Response(description="Order settled")}
)
@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def settle_order(request, order_id):
    try:
        order = get_object_or_404(Order.objects.select_related("outlet__company", "table_number"), id=order_id)

        if order.status not in ["completed", "ready", "payment_pending"]:
            return Response({
                "error": True,
                "message": "Order not ready for settlement"
            }, status=400)

        payments_data = request.data.get("payments", [])

        if not payments_data:
            return Response({
                "error": True,
                "message": "At least one payment is required"
            }, status=400)

        outlet = order.outlet
        has_pine_labs = bool(outlet.company and outlet.company.has_pine_labs)

        from decimal import Decimal
        total_paid = Decimal("0.00")
        pine_labs_amount = Decimal("0.00")
        machine_modes = []
        validated_payments = []

        # Validate all payment parts BEFORE saving anything
        for payment in payments_data:
            try:
                amount = Decimal(str(payment.get("amount", 0)))
            except Exception:
                amount = Decimal("0.00")
            mode = payment.get("payment_mode")

            if amount <= 0 or not mode:
                return Response({
                    "error": True,
                    "message": "Invalid payment data"
                }, status=400)

            validated_payments.append({
                "amount": str(amount),
                "payment_mode": mode,
                "transaction_id": payment.get("transaction_id"),
            })

            if has_pine_labs and mode in ("card", "upi"):
                pine_labs_amount += amount
                if mode not in machine_modes:
                    machine_modes.append(mode)

            total_paid += amount

        # Validate total payment covers the bill BEFORE saving anything
        if total_paid < order.total_price:
            return Response({
                "error": True,
                "message": f"Insufficient payment. Paid {float(total_paid)}, required {order.total_price}"
            }, status=400)

        if has_pine_labs:
            from pinelabsapi.models import PineLabsTransaction
            from pinelabsapi.services import (
                PineLabsAlreadyInProgressError,
                PineLabsConfigError,
                PineLabsRequestError,
                PineLabsTimeoutError,
                UNREACHABLE_CHECK_MSG,
                UPLOAD_TIMEOUT_MSG,
                check_pinelabs_transaction_status,
                expire_stale_unreferenced_transactions,
                fail_pinelabs_transaction,
                initiate_pinelabs_transaction,
                start_pinelabs_polling_thread,
                _broadcast_order_ws,
            )

            expire_stale_unreferenced_transactions(order)

            pending_txns = PineLabsTransaction.objects.filter(
                order=order,
                status__in=["initiated", "timeout"],
            ).order_by("-created_at", "-id")

            for prev_txn in pending_txns:
                if prev_txn.plutus_reference_id:
                    try:
                        prev_txn = check_pinelabs_transaction_status(prev_txn)
                    except (PineLabsConfigError, PineLabsRequestError):
                        if pine_labs_amount > 0:
                            return Response({
                                "error": True,
                                "message": UNREACHABLE_CHECK_MSG,
                            }, status=400)
                        continue

                    if prev_txn.status == "success":
                        order.refresh_from_db()
                        return Response({
                            "error": False,
                            "message": "Order settled successfully",
                            "data": {
                                "order_id": order.id,
                                "order_number": order.order_number,
                                "total_bill": float(order.total_price),
                                "total_paid": float(order.total_price),
                                "status": order.status,
                                "payments": prev_txn.pending_payments or [],
                            }
                        })
                    if prev_txn.status == "initiated":
                        return Response({
                            "error": True,
                            "message": "A Pine Labs payment is already in progress for this order."
                        }, status=400)
                elif prev_txn.status == "initiated" and pine_labs_amount > 0:
                    return Response({
                        "error": True,
                        "message": "A Pine Labs payment is already in progress for this order."
                    }, status=400)

        if has_pine_labs and pine_labs_amount > 0:
            combined_mode = "|".join(machine_modes)
            try:
                txn = initiate_pinelabs_transaction(
                    outlet=outlet,
                    amount=pine_labs_amount,
                    payment_mode=combined_mode,
                    order=order,
                    pending_payments=validated_payments,
                    initiated_by=request.user if request.user.is_authenticated else None,
                )
            except PineLabsAlreadyInProgressError:
                return Response({
                    "error": True,
                    "message": "A Pine Labs payment is already in progress for this order."
                }, status=400)
            except PineLabsTimeoutError:
                order.payment_status = "failed"
                order.status = "payment_pending"
                order.save(update_fields=["payment_status", "status", "updated_at"])
                _broadcast_order_ws(
                    outlet.id,
                    UPLOAD_TIMEOUT_MSG,
                    {
                        "order_id": order.id,
                        "status": order.status,
                        "payment_status": "failed",
                        "pine_labs_msg": UPLOAD_TIMEOUT_MSG,
                    },
                )
                return Response({
                    "error": True,
                    "message": UPLOAD_TIMEOUT_MSG,
                    "data": {
                        "order_id": order.id,
                        "order_number": order.order_number,
                        "total_bill": float(order.total_price),
                        "total_paid": float(total_paid),
                        "status": order.status,
                        "payment_status": order.payment_status,
                    }
                }, status=502)
            except (PineLabsConfigError, PineLabsRequestError) as exc:
                err_msg = str(exc) if isinstance(exc, PineLabsConfigError) else "Unable to reach Pine Labs. Please try again."
                order.payment_status = "failed"
                order.status = "payment_pending"
                order.save(update_fields=["payment_status", "status", "updated_at"])
                _broadcast_order_ws(
                    outlet.id,
                    f"PineLabs Payment Failed: {err_msg}",
                    {
                        "order_id": order.id,
                        "status": order.status,
                        "payment_status": "failed",
                        "pine_labs_msg": err_msg.upper(),
                    },
                )
                return Response({
                    "error": True,
                    "message": err_msg,
                    "data": {
                        "order_id": order.id,
                        "order_number": order.order_number,
                        "total_bill": float(order.total_price),
                        "total_paid": float(total_paid),
                        "status": order.status,
                        "payment_status": order.payment_status,
                    }
                }, status=502)

            if txn.status == "initiated" and txn.plutus_reference_id:
                order.status = "payment_pending"
                order.payment_status = "pending"
                order.mode = payments_data[0]["payment_mode"]
                order.save()
                start_pinelabs_polling_thread(txn.id)
            else:
                fail_pinelabs_transaction(
                    txn,
                    "failed",
                    txn.response_code,
                    txn.response_message or "INIT_FAILED",
                    txn.raw_response,
                )
                order.refresh_from_db()
                return Response({
                    "error": True,
                    "message": txn.response_message or "PineLabs Transaction Failed.",
                    "data": {
                        "order_id": order.id,
                        "order_number": order.order_number,
                        "total_bill": float(order.total_price),
                        "total_paid": float(total_paid),
                        "status": order.status,
                        "payment_status": order.payment_status,
                    }
                }, status=400)

            return Response({
                "error": False,
                "message": "PineLabs Transaction Initiated. Awaiting tap.",
                "data": {
                    "order_id": order.id,
                    "order_number": order.order_number,
                    "total_bill": float(order.total_price),
                    "total_paid": float(total_paid),
                    "status": order.status,
                    "payment_status": order.payment_status
                }
            })
        else:
            # Normal settlement (has_pine_labs False, or cash/coupon only)
            from v1.order_status import mark_paid
            for p in validated_payments:
                OrderPayment.objects.create(
                    order=order,
                    amount=Decimal(p["amount"]),
                    payment_mode=p["payment_mode"],
                    transaction_id=p.get("transaction_id"),
                )

            order.mode = payments_data[0]["payment_mode"]
            mark_paid(order)
            order.save()

        # Table handling
        table = order.table_number
        if table:
            table.status = "paid"
            table.current_order = None
            table.save()

        return Response({
            "error": False,
            "message": "Order settled successfully",
            "data": {
                "order_id": order.id,
                "order_number": order.order_number,
                "total_bill": float(order.total_price),
                "total_paid": float(total_paid),
                "status": order.status,
                "payments": payments_data
            }
        })

    except Exception as e:
        return Response({"error": True, "details": str(e)}, status=500)





check_status_schema = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    required=['ptrn'],
    properties={
        'ptrn': openapi.Schema(type=openapi.TYPE_STRING)
    }
)

@swagger_auto_schema(
    method='post',
    operation_description="Check PineLabs transaction status",
    request_body=check_status_schema
)
@api_view(['POST'])
@permission_classes([IsCompanyStaff])
def check_payment_status(request):
    try:
        ptrn = request.data.get("ptrn")
        from pinelabsapi.models import PineLabsTransaction
        from pinelabsapi.services import (
            check_pinelabs_transaction_status,
            raw_pinelabs_status_check,
        )
        from userauth.security import get_user_company

        txn = PineLabsTransaction.objects.select_related("outlet__company", "order").filter(
            plutus_reference_id=str(ptrn)
        ).order_by("-created_at", "-id").first()

        if txn:
            txn = check_pinelabs_transaction_status(txn)
            return JsonResponse(txn.raw_response or {})

        order = Order.objects.select_related("outlet__company").filter(
            plutus_transaction_reference_id=str(ptrn)
        ).first()
        outlet = order.outlet if order else None
        if not outlet and request.user and request.user.is_authenticated:
            comp = get_user_company(request.user)
            outlet = Outlet.objects.filter(company=comp).first() if comp else None

        if outlet:
            data, _ = raw_pinelabs_status_check(outlet, ptrn)
            return JsonResponse(data)

        return JsonResponse({"error": True, "details": "Transaction not found"}, status=404)

    except Exception as e:
        return JsonResponse({"error": True, "details": str(e)}, status=500)





confirm_payment_schema = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    required=['order_number', 'status'],
    properties={
        'order_number': openapi.Schema(type=openapi.TYPE_STRING),
        'status': openapi.Schema(type=openapi.TYPE_STRING, description="SUCCESS / FAILED"),
    }
)

@swagger_auto_schema(
    method='post',
    operation_description="Confirm payment after frontend polling",
    request_body=confirm_payment_schema
)
@api_view(['POST'])
@authentication_classes([OptionalTokenAuthentication])
@permission_classes([AllowAny])
def confirm_payment(request):
    try:
        from v1.order_status import (
            CLOSED_STATUSES,
            STATUS_CANCELLED,
            STATUS_COMPLETED,
            STATUS_CONFIRMED,
            STATUS_DRAFT,
            STATUS_PAYMENT_PENDING,
            STATUS_PENDING,
            STATUS_PENDING_CONFIRMATION,
            STATUS_READY,
            STATUS_SETTLED,
        )

        order_number = request.data.get("order_number")
        req_status = request.data.get("status")

        order = Order.objects.get(order_number=order_number)

        if order.status in CLOSED_STATUSES:
            return JsonResponse({
                "error": False,
                "message": "Order updated",
                "order_status": order.status
            })

        if req_status == "SUCCESS":
            if order.status in (
                STATUS_DRAFT,
                STATUS_PENDING_CONFIRMATION,
                STATUS_PENDING,
                STATUS_PAYMENT_PENDING,
            ):
                order.status = STATUS_CONFIRMED
                order.payment_status = "success"
            else:
                order.payment_status = "success"
                if order.status in (STATUS_COMPLETED, STATUS_READY) and order.table_number is None:
                    order.status = STATUS_SETTLED
        else:
            order.status = STATUS_CANCELLED
            order.payment_status = "failed"

        order.save()

        return JsonResponse({
            "error": False,
            "message": "Order updated",
            "order_status": order.status
        })

    except Order.DoesNotExist:
        return JsonResponse({"error": True, "message": "Order not found"}, status=404)
    except Exception as e:
        return JsonResponse({"error": True, "details": str(e)}, status=500)
    
    
    

STATUS_TRANSITIONS = {
    'draft': ['pending', 'cancelled'],
    'pending': ['processing', 'rejected'],
    'processing': ['ready', 'rejected'],
    'ready': ['completed'],
    'completed': ['payment_pending'],
    'payment_pending': ['settled'],
    'settled': [],
    'cancelled': [],
    'rejected': [],
}


@swagger_auto_schema(
    method='patch',
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['status'],
        properties={
            'status': openapi.Schema(type=openapi.TYPE_STRING)
        }
    )
)
@api_view(['PATCH'])
@permission_classes([IsCompanyStaff])
def change_order_status(request, order_id):
    from v1.order_status import (
        ALLOWED_ORDER_STATUSES,
        CLOSED_STATUSES,
        STATUS_COMPLETED,
        STATUS_READY,
        mark_kitchen_done,
    )

    try:

        order = Order.objects.select_related(
            'table_number'
        ).get(id=order_id)

    except Order.DoesNotExist:

        return Response({
            "error": "Order not found"
        }, status=404)

    raw_status = request.data.get('status')

    if not raw_status:

        return Response({
            "error": "Status is required"
        }, status=400)

    new_status = str(raw_status).strip().lower()
    if new_status not in ALLOWED_ORDER_STATUSES:
        return Response({
            "error": True,
            "message": f"Invalid status '{raw_status}'."
        }, status=400)

    if order.status == 'settled' and new_status in ('cancelled', 'rejected'):
        return Response(
            {
                "error": True,
                "code": "ORDER_ALREADY_SETTLED",
                "message": "This order is already settled and cannot be cancelled.",
                "detail": "This order is already settled and cannot be cancelled.",
            },
            status=400,
        )

    if order.status in CLOSED_STATUSES and new_status not in CLOSED_STATUSES:
        return Response({
            "error": True,
            "code": "ORDER_NOT_ACTIVE",
            "detail": "This order is no longer active. Please refresh the screen."
        }, status=400)

    if new_status in (STATUS_COMPLETED, STATUS_READY):
        mark_kitchen_done(order, target_status=new_status)
    else:
        order.status = new_status

    order.save()

    # -----------------------------------------
    # TABLE STATUS FLOW
    # -----------------------------------------
    if order.table_number:

        table = order.table_number

        if order.status in ['pending', 'processing']:

            table.status = 'running_kot'

        elif order.status in ['ready', 'completed']:

            table.status = 'running'

        elif order.status == 'settled':

            table.status = 'paid'

        table.save()

    return Response({
        "message": "Order status updated successfully",
        "order_id": order.id,
        "new_status": order.status
    })







@swagger_auto_schema(method='delete')
@api_view(['DELETE'])
@permission_classes([IsCompanyStaff])
def delete_draft_order(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({"error": "Order not found"}, status=404)

    if order.status != 'draft':
        return Response({
            "error": "Only draft orders can be deleted"
        }, status=400)

    order.delete()

    return Response({
        "message": "Draft order deleted successfully"
    })

