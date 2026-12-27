from rest_framework import serializers
from .models import Ticket, TicketMedia

class TicketMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketMedia
        fields = ['id', 'file', 'uploaded_at']

class TicketSerializer(serializers.ModelSerializer):

    media_files = TicketMediaSerializer(many=True, read_only=True)

    class Meta:
        model = Ticket
        fields = [
            'id', 'title', 'description', 'media_files',
            'outlet', 'raised_by', 'status',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
