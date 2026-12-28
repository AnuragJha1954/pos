import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer


@database_sync_to_async
def _outlet_has_active_plan(outlet_id):
    from v1.models import Outlet
    from userauth.security import get_company_active_plan_assignment

    outlet = Outlet.objects.select_related('company').filter(id=outlet_id).first()
    if not outlet or not outlet.company:
        return False
    return get_company_active_plan_assignment(outlet.company) is not None


class OrderNotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.outlet_id = self.scope['url_route']['kwargs']['outlet_id']
        self.room_group_name = f'outlet_{self.outlet_id}_orders'

        if not await _outlet_has_active_plan(self.outlet_id):
            await self.close(code=4403)
            return

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    # Receive message from room group
    async def new_order_notification(self, event):
        message = event['message']
        order_data = event.get('order_data', {})

        # Send message to WebSocket
        await self.send(text_data=json.dumps({
            'type': 'new_order',
            'message': message,
            'order_data': order_data
        }))

class KOTLoginConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.device_id = self.scope['url_route']['kwargs']['device_id']
        self.room_group_name = f'kot_login_{self.device_id}'

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def kot_login_status(self, event):
        status = event.get('status')
        message = event.get('message')

        await self.send(text_data=json.dumps({
            'status': status,
            'message': message
        }))
