from datetime import timedelta
import random
import string

from dateutil.relativedelta import relativedelta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from subscriptions.models import SubscriptionTransaction
from userauth.plans import ULTRA_FREE_DAYS, ULTRA_FREE_PLAN_NAME, get_ultra_free_plan
from users.models import CustomUser
from v1.models import (
    Company,
    Employee,
    Outlet,
    OutletAccess,
    Plan,
    PlanAssignment,
)

def generate_random_password(length=10):
    characters = (
        string.ascii_letters +   # a-zA-Z
        string.digits +          # 0-9
        "!@#$%^&*()_+"           # special chars
    )
    return ''.join(random.choice(characters) for _ in range(length))


class CompanyUserSerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=255)
    email = serializers.EmailField()
    number_of_outlets = serializers.IntegerField()
    number_of_employees = serializers.IntegerField()
    phone_number = serializers.CharField(max_length=15)
    verified = serializers.BooleanField(default=False)
    plan_name = serializers.CharField(max_length=50, required=False, allow_blank=True, allow_null=True, default="")

    def validate_email(self, value):
        return value.strip()

    def validate_phone_number(self, value):
        return value.strip()

    def _find_unfinished_signup(self, email, phone):
        user = CustomUser.objects.select_related('company').filter(email__iexact=email).first()
        if not user or not user.company:
            return None
        if user.phone_number != phone:
            return None
        if user.verified is not False or not user.plain_password or user.role != 'manager':
            return None
        if CustomUser.objects.filter(company=user.company).count() != 1:
            return None
        if Outlet.objects.filter(company=user.company).exists():
            return None
        if Employee.objects.filter(email__iexact=email).exclude(user=user).exists():
            return None
        if CustomUser.objects.filter(phone_number=phone).exclude(id=user.id).exists():
            return None
        return user

    def validate(self, attrs):
        email = attrs['email'].strip()
        phone = attrs['phone_number'].strip()
        attrs['email'] = email
        attrs['phone_number'] = phone

        unfinished_user = self._find_unfinished_signup(email, phone)
        if unfinished_user is not None:
            attrs['_unfinished_user'] = unfinished_user
            return attrs

        if (
            CustomUser.objects.filter(email__iexact=email).exists()
            or Employee.objects.filter(email__iexact=email).exists()
        ):
            raise serializers.ValidationError({
                "email": ["This email is already registered. Please log in."]
            })

        if CustomUser.objects.filter(phone_number=phone).exists():
            raise serializers.ValidationError({
                "phone_number": ["This phone number is already registered. Please log in."]
            })

        return attrs

    def _unique_username(self, company_name):
        base = company_name.lower().replace(" ", "_")[:150]
        if not CustomUser.objects.filter(username=base).exists():
            return base
        n = 2
        while True:
            suffix = f"_{n}"
            candidate = f"{base[:150 - len(suffix)]}{suffix}"
            if not CustomUser.objects.filter(username=candidate).exists():
                return candidate
            n += 1

    def create(self, validated_data):
        unfinished_user = validated_data.pop('_unfinished_user', None)
        email = validated_data['email']
        phone = validated_data['phone_number']
        today = timezone.localdate()

        with transaction.atomic():
            if unfinished_user is not None:
                company = unfinished_user.company
                company.name = validated_data['company_name']
                company.number_of_outlets = validated_data['number_of_outlets']
                company.number_of_employees = validated_data['number_of_employees']
                company.save(update_fields=['name', 'number_of_outlets', 'number_of_employees'])

                assignments = list(
                    PlanAssignment.objects.filter(user=unfinished_user).select_related('plan')
                )
                if len(assignments) == 1:
                    pa = assignments[0]
                    if pa.plan.plan_name == ULTRA_FREE_PLAN_NAME and pa.plan.price_tenure == 'trial':
                        pa.valid_till = today + timedelta(days=ULTRA_FREE_DAYS)
                        pa.status = 'active'
                        pa.save(update_fields=['valid_till', 'status'])
                elif len(assignments) == 0:
                    PlanAssignment.objects.create(
                        plan=get_ultra_free_plan(),
                        user=unfinished_user,
                        valid_till=today + timedelta(days=ULTRA_FREE_DAYS),
                        status='active',
                    )

                if not Employee.objects.filter(user=unfinished_user).exists():
                    Employee.objects.create(
                        company=company,
                        user=unfinished_user,
                        email=unfinished_user.email,
                        phone_number=unfinished_user.phone_number,
                        role='manager',
                    )

                return unfinished_user

            username = self._unique_username(validated_data['company_name'])

            company = Company.objects.create(
                name=validated_data['company_name'],
                number_of_outlets=validated_data['number_of_outlets'],
                number_of_employees=validated_data['number_of_employees'],
            )

            password = generate_random_password()

            user = CustomUser.objects.create_user(
                username=username,
                email=email,
                phone_number=phone,
                verified=False,
                company=company,
                password=password,
            )

            user.plain_password = password
            user.role = 'manager'
            user.save()

            # Check for paid subscription
            paid_transaction = SubscriptionTransaction.objects.filter(
                Q(email__iexact=email) | Q(phone_number=phone),
                status='SUCCESS',
                user__isnull=True,
            ).first()

            if paid_transaction and paid_transaction.plan:
                assigned_plan = paid_transaction.plan

                if assigned_plan.price_tenure == 'monthly':
                    valid_till = today + relativedelta(months=1)
                elif assigned_plan.price_tenure == 'quarterly':
                    valid_till = today + relativedelta(months=3)
                elif assigned_plan.price_tenure == 'annually':
                    valid_till = today + relativedelta(years=1)
                else:
                    valid_till = today + timedelta(days=30)

                PlanAssignment.objects.create(
                    plan=assigned_plan,
                    user=user,
                    valid_till=valid_till,
                    status='active',
                )

                paid_transaction.user = user
                paid_transaction.save()
            else:
                PlanAssignment.objects.create(
                    plan=get_ultra_free_plan(),
                    user=user,
                    valid_till=today + timedelta(days=ULTRA_FREE_DAYS),
                    status='active',
                )

            Employee.objects.create(
                company=company,
                user=user,
                email=email,
                phone_number=phone,
                role='manager',
            )

            return user




class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()
    
    
    
    
class OTPVerificationSerializer(serializers.Serializer):
    otp = serializers.CharField(max_length=6)
    
    
    
    
class CustomUserLoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    role = serializers.CharField(required=True)

    def validate(self, data):
        username = data.get('username')
        password = data.get('password')
        role = data.get('role')

        if not username or not password or not role:
            raise serializers.ValidationError("Username/Phone, password, and role are required.")

        # If role is manager, enforce email only
        if role.lower() == 'manager':
            if '@' not in username:
                raise serializers.ValidationError("Managers can only login via email id and password.")
            try:
                user = CustomUser.objects.get(email=username)
            except CustomUser.DoesNotExist:
                raise serializers.ValidationError("Invalid email or password.")
        else:
            # For other roles, allow email or phone number
            user = CustomUser.objects.filter(Q(email=username) | Q(phone_number=username)).first()
            if not user:
                raise serializers.ValidationError("Invalid credentials.")

        # Check if the password matches
        if not user.check_password(password):
            raise serializers.ValidationError("Invalid credentials.")

        # Check role permission (either on CustomUser or Employee model)
        has_role = False
        if user.role and user.role.lower() == role.lower():
            has_role = True
        elif Employee.objects.filter(user=user, role__iexact=role).exists():
            has_role = True

        if not has_role:
            raise serializers.ValidationError(f"Access denied: User does not have the '{role}' role.")

        data['user'] = user
        return data    



