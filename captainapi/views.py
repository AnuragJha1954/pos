from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from userauth.security import IsAuthenticatedAndPlanActive, IsCompanyStaff
from v1.models import OutletAccess, Table, Menu, Order, OrderItem, Employee
from qr.views import product_list as qr_product_list
from counterapi.views import place_order as counter_place_order

def check_outlet_access(user, outlet_id):
    employee = Employee.objects.filter(user=user).first()
    if not employee:
        return False
    return OutletAccess.objects.filter(employee=employee, outlet_id=outlet_id).exists()

# -----------------------------------------
# GET TABLES
# -----------------------------------------
@swagger_auto_schema(
    method='get',
    operation_summary="Captain: Get Tables",
    operation_description="Fetch all tables and their statuses for the given outlet."
)
@api_view(['GET'])
@permission_classes([IsAuthenticatedAndPlanActive, IsCompanyStaff])
def get_tables(request, outlet_id):
    if not check_outlet_access(request.user, outlet_id):
        return Response({'error': True, 'message': 'Access denied to this outlet'}, status=403)
        
    tables = Table.objects.filter(outlet_id=outlet_id)
    data = []
    
    for table in tables:
        current_order = table.current_order
        # Include basic order info if table is occupied
        order_info = None
        if current_order and current_order.status != 'settled':
            order_info = {
                'id': current_order.id,
                'order_number': current_order.order_number,
                'total_price': current_order.total_price,
            }
            
        data.append({
            'id': table.id,
            'table_number': table.table_number,
            'status': table.status,
            'current_order': order_info
        })
        
    return Response({'error': False, 'data': data})

# -----------------------------------------
# GET PRODUCTS
# -----------------------------------------
@swagger_auto_schema(
    method='get',
    operation_summary="Captain: Get Products",
    operation_description="Fetch the complete product catalog for the given outlet."
)
@api_view(['GET'])
@permission_classes([IsAuthenticatedAndPlanActive, IsCompanyStaff])
def get_products(request, outlet_id):
    if not check_outlet_access(request.user, outlet_id):
        return Response({'error': True, 'message': 'Access denied to this outlet'}, status=403)
        
    return qr_product_list(request._request, outlet_id)

# -----------------------------------------
# PLACE ORDER WRAPPER
# -----------------------------------------
@swagger_auto_schema(
    method='post',
    operation_summary="Captain: Place/Append Order",
    operation_description="Punch a new order or add items to an existing table. This internally hands off to the main counter place_order method."
)
@api_view(['POST'])
@permission_classes([IsAuthenticatedAndPlanActive, IsCompanyStaff])
def place_order(request, outlet_id):
    if not check_outlet_access(request.user, outlet_id):
        return Response({'error': True, 'message': 'Access denied to this outlet'}, status=403)
        
    # Inject captain mode logic if necessary, then call counter API
    # Since counter_place_order is an @api_view, it expects a DRF Request. 
    # request._request is the raw WSGI request, but DRF handles nested api_views gracefully most times.
    # To be perfectly safe, we just return the execution of the counter view directly!
    
    return counter_place_order(request._request, outlet_id)

# -----------------------------------------
# GET ACTIVE ORDER
# -----------------------------------------
@swagger_auto_schema(
    method='get',
    operation_summary="Captain: Get Active Order",
    operation_description="Fetch details of the currently running order for a specific table.",
    manual_parameters=[
        openapi.Parameter('table_number', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=True)
    ]
)
@api_view(['GET'])
@permission_classes([IsAuthenticatedAndPlanActive, IsCompanyStaff])
def get_active_order(request, outlet_id):
    if not check_outlet_access(request.user, outlet_id):
        return Response({'error': True, 'message': 'Access denied to this outlet'}, status=403)
        
    table_id = request.GET.get('table_number')
    if not table_id:
        return Response({'error': True, 'message': 'table_number is required'}, status=400)
        
    try:
        table = Table.objects.get(id=table_id, outlet_id=outlet_id)
    except Table.DoesNotExist:
        return Response({'error': True, 'message': 'Table not found'}, status=404)
        
    order = table.current_order
    if not order or order.status == 'settled':
        return Response({'error': True, 'message': 'No active order for this table'}, status=404)
        
    items = []
    for item in order.items.all():
        items.append({
            'id': item.id,
            'product_name': item.product.name if item.product else '',
            'variant_name': item.product_variant.name if item.product_variant else '',
            'quantity': item.quantity,
            'price': item.price,
            'total_price': item.total_price,
            'status': item.status
        })
        
    data = {
        'order_id': order.id,
        'order_number': order.order_number,
        'status': order.status,
        'total_price': order.total_price,
        'items': items
    }
    
    return Response({'error': False, 'data': data})

# -----------------------------------------
# REQUEST CHECKOUT
# -----------------------------------------
@swagger_auto_schema(
    method='post',
    operation_summary="Captain: Request Checkout",
    operation_description="Mark an order as Payment Pending to alert the counter."
)
@api_view(['POST'])
@permission_classes([IsAuthenticatedAndPlanActive, IsCompanyStaff])
def request_checkout(request, outlet_id, order_id):
    if not check_outlet_access(request.user, outlet_id):
        return Response({'error': True, 'message': 'Access denied to this outlet'}, status=403)
        
    try:
        order = Order.objects.get(id=order_id, outlet_id=outlet_id)
        if order.status == 'settled':
            return Response({'error': True, 'message': 'Order is already settled'}, status=400)
            
        order.status = 'payment_pending'
        order.save()
        
        return Response({'error': False, 'message': 'Checkout requested successfully'})
    except Order.DoesNotExist:
        return Response({'error': True, 'message': 'Order not found'}, status=404)
