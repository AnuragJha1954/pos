from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.db import migrations
from django.utils import timezone


def seed_plans_and_assignments(apps, schema_editor):
    Plan = apps.get_model('v1', 'Plan')
    PlanAssignment = apps.get_model('v1', 'PlanAssignment')
    Company = apps.get_model('v1', 'Company')
    Employee = apps.get_model('v1', 'Employee')
    app_label, model_name = settings.AUTH_USER_MODEL.split('.')
    CustomUser = apps.get_model(app_label, model_name)

    target_plans = [
        ('Basic', Decimal('10000.00')),
        ('Pro', Decimal('15000.00')),
        ('Ultra', Decimal('20000.00')),
    ]

    basic_plan = None
    for name, price in target_plans:
        existing = Plan.objects.filter(plan_name=name, price_tenure='annually').order_by('id').first()
        if existing:
            existing.plan_price = price
            existing.save(update_fields=['plan_price'])
            plan_obj = existing
        else:
            plan_obj = Plan.objects.create(
                plan_name=name,
                plan_price=price,
                price_tenure='annually',
                permissions={},
            )
        if name == 'Basic':
            basic_plan = plan_obj

    today = timezone.localdate()
    valid_till = today + timedelta(days=365)

    for company in Company.objects.all():
        company_user_ids = set(
            CustomUser.objects.filter(company=company).values_list('id', flat=True)
        )
        employee_user_ids = set(
            Employee.objects.filter(company=company).values_list('user_id', flat=True)
        )
        all_user_ids = company_user_ids | employee_user_ids

        if all_user_ids and PlanAssignment.objects.filter(
            user_id__in=all_user_ids,
            status='active',
            valid_till__gte=today,
        ).exists():
            continue

        owner = (
            CustomUser.objects.filter(company=company, role='manager').order_by('id').first()
            or CustomUser.objects.filter(company=company).order_by('id').first()
        )
        if not owner:
            continue

        PlanAssignment.objects.create(
            user=owner,
            plan=basic_plan,
            valid_till=valid_till,
            status='active',
        )


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('v1', '0058_remove_plan_has_kot_company_has_kot_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(seed_plans_and_assignments, reverse_noop),
    ]
