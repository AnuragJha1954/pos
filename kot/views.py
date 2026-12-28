from django.shortcuts import render

from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from userauth.security import HasKOTAccess, IsCompanyStaff, OptionalTokenAuthentication, get_active_plan_assignment, get_user_company
from v1.order_status import (
    KITCHEN_STATUSES,
    STATUS_COMPLETED,
    STATUS_PROCESSING,
    STATUS_READY,
    mark_kitchen_done,
)

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone
from v1.models import PlanAssignment, Plan
from v1.serializers import OutletSerializer, EmployeeSerializer

from v1.models import (
    Order,
    OrderItem,
    Customer,
    Outlet,
    Employee,
    OutletAccess,
    KOTDevice,
)

from rest_framework.authtoken.models import Token

from .serializers import (
    OrderSerializer,
    CustomUserCounterLoginSerializer
)
# Create your views here.

@swagger_auto_schema(
    method='get',
    operation_description="Retrieve all pending, confirmed, and processing orders of a specific outlet for KOT.",
    responses={200: OrderSerializer(many=True)}
)
@api_view(['GET'])
@permission_classes([HasKOTAccess, IsCompanyStaff])
def get_orders_for_kot(request, outlet_id):
    orders = Order.objects.filter(
        outlet_id=outlet_id,
        status__in=KITCHEN_STATUSES
    ).order_by('-order_date')

    serializer = OrderSerializer(orders, many=True)
    return Response(serializer.data)




@swagger_auto_schema(
    method='patch',
    operation_description="Change the status of an order to 'processing'.",
    responses={
        200: OrderSerializer(),
        400: 'Order is no longer active',
        404: 'Order not found'
    }
)
@api_view(['PATCH'])
@permission_classes([HasKOTAccess, IsCompanyStaff])
def change_order_status_to_processing(request, order_id):
    try:
        # Fetch the order by ID
        order = Order.objects.get(id=order_id)

        if order.status not in KITCHEN_STATUSES:
            return Response({
                'error': True,
                'code': 'ORDER_NOT_ACTIVE',
                'detail': 'This order is no longer active. Please refresh the screen.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Update the status to 'processing'
        order.status = STATUS_PROCESSING
        order.save()

        # Serialize the updated order
        serializer = OrderSerializer(order)

        # Return the success response in the desired format
        return Response({
            'error': False,
            'detail': 'Order status updated successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

    except Order.DoesNotExist:
        return Response({
            'error': True,
            'detail': 'Order not found'
        }, status=status.HTTP_404_NOT_FOUND)
    
    



@swagger_auto_schema(
    method='patch',
    operation_description="Change the status of an order to 'completed'.",
    responses={
        200: OrderSerializer(),
        400: 'Order is no longer active',
        404: 'Order not found'
    }
)
@api_view(['PATCH'])
@permission_classes([HasKOTAccess, IsCompanyStaff])
def change_order_status_to_completed(request, order_id):
    try:
        # Fetch the order by ID
        order = Order.objects.get(id=order_id)

        if order.status not in KITCHEN_STATUSES and order.status != STATUS_READY:
            return Response({
                'error': True,
                'code': 'ORDER_NOT_ACTIVE',
                'detail': 'This order is no longer active. Please refresh the screen.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Mark kitchen work done (settles immediately if takeaway & paid)
        mark_kitchen_done(order, target_status=STATUS_COMPLETED)
        order.save()

        # Serialize the updated order
        serializer = OrderSerializer(order)

        # Return the success response in the desired format
        return Response({
            'error': False,
            'detail': 'Order status updated successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

    except Order.DoesNotExist:
        return Response({
            'error': True,
            'detail': 'Order not found'
        }, status=status.HTTP_404_NOT_FOUND)
        
        









@swagger_auto_schema(
    method='post',
    operation_description="KOT device login with device binding",
    manual_parameters=[
        openapi.Parameter('device_id', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=True),
        openapi.Parameter('outlet_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=True),
    ],
    request_body=CustomUserCounterLoginSerializer,
    responses={
        200: openapi.Response(description="KOT login success"),
        400: "Bad Request",
        403: "Forbidden"
    }
)
@api_view(['POST'])
@authentication_classes([OptionalTokenAuthentication])
@permission_classes([AllowAny])
def kot_login(request):
    try:
        device_id = request.data.get("device_id")

        if not device_id:
            return Response({"error": True, "message": "device_id is required"}, status=400)

        serializer = CustomUserCounterLoginSerializer(data=request.data)

        channel_layer = get_channel_layer()

        if not serializer.is_valid():
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'kot_login_{device_id}',
                    {'type': 'kot_login_status', 'status': 'error', 'message': 'Login failed'}
                )
            return Response({"error": True, "message": "Invalid credentials"}, status=400)

        user = serializer.validated_data["user"]
        try:
            employee = Employee.objects.get(user=user)
        except Employee.DoesNotExist:
            return Response({"error": True, "message": "User is not an employee"}, status=400)

        # Enforce Plan & company KOT checks manually (since AllowAny)
        plan_assignment = get_active_plan_assignment(user, employee=employee)
        if not plan_assignment:
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'kot_login_{device_id}',
                    {'type': 'kot_login_status', 'status': 'error', 'message': 'Active plan required'}
                )
            return Response({"error": True, "message": "Your subscription plan is expired or inactive."}, status=403)

        company = get_user_company(user, employee=employee)
        if not company or not company.has_kot:
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'kot_login_{device_id}',
                    {'type': 'kot_login_status', 'status': 'error', 'message': 'KOT is not enabled for this company'}
                )
            return Response({"error": True, "message": "Your active plan does not support KOT"}, status=403)

        # Device logic: check if user already has a device
        existing_device_for_user = KOTDevice.objects.filter(registered_by=employee).first()
        if existing_device_for_user and existing_device_for_user.device_id != device_id:
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'kot_login_{device_id}',
                    {'type': 'kot_login_status', 'status': 'error', 'message': 'Device already registered'}
                )
            return Response({"error": True, "message": "You already have a device registered"}, status=400)

        device = KOTDevice.objects.filter(device_id=device_id).first()

        if device:
            device.is_logged_in = True
            device.registered_by = employee
            device.save()
        else:
            device = KOTDevice.objects.create(
                device_id=device_id,
                registered_by=employee,
                is_logged_in=True
            )

        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f'kot_login_{device_id}',
                {'type': 'kot_login_status', 'status': 'success', 'message': 'Login successful'}
            )

        return Response({
            "error": False,
            "message": "KOT login successful"
        })

    except Exception as e:
        return Response({
            "error": True,
            "details": str(e)
        }, status=500)










@swagger_auto_schema(
    method='post',
    operation_description="Deregister KOT device",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['outlet_id'],
        properties={
            'outlet_id': openapi.Schema(type=openapi.TYPE_INTEGER)
        }
    ),
    responses={200: openapi.Response(description="Device removed")}
)
@api_view(['POST'])
@permission_classes([HasKOTAccess, IsCompanyStaff])
def deregister_kot_device(request):
    try:
        device_id = request.data.get("device_id")

        if not device_id:
            return Response({
                "error": True,
                "message": "device_id is required"
            }, status=400)

        device = KOTDevice.objects.filter(device_id=device_id).first()

        if not device:
            return Response({
                "error": True,
                "message": "Device not found"
            }, status=404)

        device.delete()

        return Response({
            "error": False,
            "message": "Device deregistered successfully"
        })

    except Exception as e:
        return Response({
            "error": True,
            "details": str(e)
        }, status=500)




@swagger_auto_schema(
    method='get',
    operation_description="Check KOT device login status",
    manual_parameters=[
        openapi.Parameter('device_id', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=True),
    ],
    responses={
        200: openapi.Response(description="KOT status fetched"),
        404: "Device not found"
    }
)
@api_view(['GET'])
@authentication_classes([OptionalTokenAuthentication])
@permission_classes([AllowAny])
def check_kot_status(request):
    try:
        device_id = request.GET.get("device_id")

        if not device_id:
            return Response({"error": True, "message": "device_id is required"}, status=400)

        try:
            device = KOTDevice.objects.get(device_id=device_id)
        except KOTDevice.DoesNotExist:
            return Response({"error": True, "message": "Device not registered"}, status=404)

        if not device.is_logged_in:
             return Response({"error": True, "message": "Device not logged in"}, status=403)

        employee = device.registered_by
        user = employee.user
        
        token, _ = Token.objects.get_or_create(user=user)
        
        # Determine plan
        plan_assignment = get_active_plan_assignment(user, employee=employee)
        company = get_user_company(user, employee=employee)

        plan_data = None
        if plan_assignment:
            plan_data = {
                "plan_name": plan_assignment.plan.plan_name,
                "has_kot": bool(company.has_kot) if company else False,
                "valid_till": plan_assignment.valid_till
            }

        outlets = OutletAccess.objects.filter(employee=employee).values_list('outlet', flat=True)
        outlet_data = OutletSerializer(Outlet.objects.filter(id__in=outlets), many=True).data

        return Response({
            "error": False,
            "device_id": device.device_id,
            "is_logged_in": device.is_logged_in,
            "is_active": device.is_active,
            "token": token.key,
            "employee": EmployeeSerializer(employee).data,
            "outlets": outlet_data,
            "plan": plan_data
        })

    except Exception as e:
        return Response({"error": True, "details": str(e)}, status=500)








