import base64
import json
import traceback
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from userauth.security import IsAuthenticatedAndPlanActive, IsCompanyStaff
from v1.models import Outlet, OutletAccess, Category, Product, ProductVariant, Menu, Employee
import google.generativeai as genai
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

def encode_image(file_obj):
    return base64.b64encode(file_obj.read()).decode('utf-8')

@swagger_auto_schema(
    method='post',
    operation_summary="AI Menu Import",
    operation_description="Upload a restaurant menu image. Google Gemini AI will extract the categories, products, and variants from the image and automatically save them to the specified outlet.",
    manual_parameters=[
        openapi.Parameter('image', openapi.IN_FORM, type=openapi.TYPE_FILE, required=True, description='Menu image to parse')
    ],
    responses={
        200: openapi.Response("Successful extraction and import", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'error': openapi.Schema(type=openapi.TYPE_BOOLEAN, example=False),
                'message': openapi.Schema(type=openapi.TYPE_STRING, example='Menu imported successfully using Google Gemini.'),
                'stats': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'categories_imported': openapi.Schema(type=openapi.TYPE_INTEGER, example=3),
                        'products_imported': openapi.Schema(type=openapi.TYPE_INTEGER, example=12),
                        'variants_imported': openapi.Schema(type=openapi.TYPE_INTEGER, example=4),
                    }
                )
            }
        )),
        400: openapi.Response("Bad request (e.g., no image provided)"),
        403: openapi.Response("Forbidden - No outlet access or invalid plan"),
        404: openapi.Response("Outlet not found"),
        500: openapi.Response("Server error / AI Parsing failed")
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticatedAndPlanActive, IsCompanyStaff])
@parser_classes([MultiPartParser, FormParser])
def import_menu_from_image(request, outlet_id):
    try:
        user = request.user
        
        # Security Check: Ensure user has access to this outlet
        employee = Employee.objects.filter(user=user).first()
        if employee:
            has_access = OutletAccess.objects.filter(employee=employee, outlet_id=outlet_id).exists()
            if not has_access:
                return Response({'error': True, 'message': 'You do not have access to this outlet.'}, status=403)
        else:
            return Response({'error': True, 'message': 'User is not an employee.'}, status=403)
            
        try:
            outlet = Outlet.objects.get(id=outlet_id)
        except Outlet.DoesNotExist:
            return Response({'error': True, 'message': 'Outlet not found.'}, status=404)

        if 'image' not in request.FILES:
            return Response({'error': True, 'message': 'No image file provided.'}, status=400)
            
        image_file = request.FILES['image']
        
        if not settings.GEMINI_API_KEY:
             return Response({'error': True, 'message': 'Gemini API key is missing from server configuration.'}, status=500)
             
        # Read the file bytes directly for Gemini
        image_bytes = image_file.read()
        
        # Configure Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        
        # We use the flash model which is free and very fast for vision tasks
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        system_prompt = (
            "You are an assistant that extracts restaurant menus from images and outputs STRICT JSON. "
            "Extract the menu items and group them by category. "
            "For each item, provide name, description, price (as a float), is_veg (boolean, true if vegetarian, false if non-veg or contains meat), "
            "and an array of variants (name, price) if any sizes or add-ons are specified. "
            "Respond purely in JSON format matching this exact schema without any markdown formatting:\n"
            "{\n"
            '  "categories": [\n'
            '    {\n'
            '      "name": "Category Name",\n'
            '      "items": [\n'
            '        {\n'
            '          "name": "Item Name",\n'
            '          "description": "Item description (or empty string)",\n'
            '          "price": 10.0,\n'
            '          "is_veg": true,\n'
            '          "variants": [\n'
            '            {"name": "Large", "price": 15.0}\n'
            '          ]\n'
            '        }\n'
            '      ]\n'
            '    }\n'
            '  ]\n'
            "}"
        )
        
        # Prepare the image part for Gemini
        image_parts = [
            {
                "mime_type": image_file.content_type or "image/jpeg",
                "data": image_bytes
            }
        ]
        
        # Generate content with JSON constraint
        response = model.generate_content(
            [system_prompt, image_parts[0]],
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
            )
        )
        
        json_response_str = response.text
        data = json.loads(json_response_str)
        
        imported_categories = 0
        imported_products = 0
        imported_variants = 0
        
        # Get or create a Menu for this outlet
        menu, _ = Menu.objects.get_or_create(
            outlet=outlet,
            name="Imported Main Menu",
            defaults={'is_enabled': True}
        )
        
        categories_data = data.get('categories', [])
        for cat_data in categories_data:
            cat_name = cat_data.get('name', 'Uncategorized')
            category, _ = Category.objects.get_or_create(
                outlet=outlet,
                name=cat_name
            )
            imported_categories += 1
            
            items_data = cat_data.get('items', [])
            for item_data in items_data:
                price = item_data.get('price') or 0.0
                
                product = Product.objects.create(
                    outlet=outlet,
                    category=category,
                    name=item_data.get('name', 'Unknown Item'),
                    description=item_data.get('description', ''),
                    price=price,
                    is_veg=item_data.get('is_veg', True),
                    is_gst_inclusive=False,
                    gst_percentage=0.0
                )
                imported_products += 1
                menu.products.add(product)
                
                variants_data = item_data.get('variants', [])
                for var_data in variants_data:
                    var_price = var_data.get('price') or price
                    ProductVariant.objects.create(
                        product=product,
                        name=var_data.get('name', 'Unknown Variant'),
                        price=var_price,
                        is_gst_inclusive=False
                    )
                    imported_variants += 1
                    
        return Response({
            'error': False,
            'message': 'Menu imported successfully using Google Gemini.',
            'stats': {
                'categories_imported': imported_categories,
                'products_imported': imported_products,
                'variants_imported': imported_variants
            }
        })
        
    except Exception as e:
        traceback.print_exc()
        return Response({'error': True, 'message': str(e)}, status=500)
