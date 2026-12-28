from django.shortcuts import render
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes,permission_classes
from rest_framework.permissions import AllowAny
from userauth.security import IsCompanyStaff
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from .models import Ticket
from .serializers import TicketSerializer

from users.models import CustomUser
from v1.models import Outlet

from rest_framework.parsers import MultiPartParser, FormParser

# Create your views here.

from drf_yasg import openapi

@swagger_auto_schema(
    method='post',
    request_body=TicketSerializer,
    responses={
        201: openapi.Response("Ticket Created", openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'error': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                'details': openapi.Schema(type=openapi.TYPE_STRING),
                'ticket': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                        'description': openapi.Schema(type=openapi.TYPE_STRING),
                        'media': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_URI),
                        'outlet': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'raised_by': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'status': openapi.Schema(type=openapi.TYPE_STRING),
                        'created_at': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                        'updated_at': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                    }
                )
            }
        )),
        400: 'Bad Request',
    },
)

@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([IsCompanyStaff])
def create_ticket(request, user_id, outlet_id):
    """
    API view to raise a new ticket.
    """
    try:
        user = CustomUser.objects.get(id=user_id)
        outlet = Outlet.objects.get(id=outlet_id)
    except (CustomUser.DoesNotExist, Outlet.DoesNotExist) as e:
        return Response({
            'error': True,
            'details': str(e)
        }, status=status.HTTP_404_NOT_FOUND)

    data = request.data.copy()
    data['raised_by'] = user.id
    data['outlet'] = outlet.id

    from .models import TicketMedia
    
    serializer = TicketSerializer(data=data)
    if serializer.is_valid():
        ticket = serializer.save()

        # Handle multiple files
        media_files = request.FILES.getlist('media')
        for file in media_files:
            TicketMedia.objects.create(ticket=ticket, file=file)

        ticket_data = TicketSerializer(ticket).data
        
        # Fix media_files URLs to be absolute
        for m in ticket_data.get('media_files', []):
            if m.get('file') and not m['file'].startswith('http'):
                m['file'] = request.build_absolute_uri(m['file'])

        return Response({
            'error': False,
            'details': 'Ticket created successfully.',
            'ticket': ticket_data
        }, status=status.HTTP_201_CREATED)

    return Response({
        'error': True,
        'details': 'Invalid data.',
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)













@swagger_auto_schema(
    method='get',
    responses={
        200: openapi.Response("List of Tickets", openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'error': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                'details': openapi.Schema(type=openapi.TYPE_STRING),
                'tickets': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'title': openapi.Schema(type=openapi.TYPE_STRING),
                            'description': openapi.Schema(type=openapi.TYPE_STRING),
                            'media': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_URI)
                            ),
                            'outlet': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'raised_by': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'status': openapi.Schema(type=openapi.TYPE_STRING),
                            'created_at': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                            'updated_at': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
                        }
                    )
                )
            }
        )),
    },
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def list_tickets(request, outlet_id):
    """
    API view to list all tickets for a specific outlet.
    """
    try:
        outlet = Outlet.objects.get(id=outlet_id)  # Get the outlet by outlet_id
    except Outlet.DoesNotExist:
        return Response({
            'error': True,
            'details': 'Outlet not found.'
        }, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        tickets = Ticket.objects.filter(outlet=outlet)  # Filter tickets by outlet
        
        # Include media URL if present
        ticket_data = []
        for ticket in tickets:
            ticket_info = TicketSerializer(ticket).data
            # Fix media_files URLs to be absolute
            for m in ticket_info.get('media_files', []):
                if m.get('file') and not m['file'].startswith('http'):
                    m['file'] = request.build_absolute_uri(m['file'])
            ticket_data.append(ticket_info)

        return Response({
            'error': False,
            'details': 'Tickets retrieved successfully.',
            'tickets': ticket_data
        })