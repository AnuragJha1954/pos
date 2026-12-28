import secrets
import string

from django.db import migrations


def backfill_manager_access_and_employee_codes(apps, schema_editor):
    Employee = apps.get_model("v1", "Employee")
    Outlet = apps.get_model("v1", "Outlet")
    OutletAccess = apps.get_model("v1", "OutletAccess")

    # 1. Grant OutletAccess to every manager missing access for any outlet of their company
    managers = Employee.objects.filter(role="manager").select_related("company")
    for mgr in managers:
        outlets = Outlet.objects.filter(company_id=mgr.company_id)
        for outlet in outlets:
            if not OutletAccess.objects.filter(employee_id=mgr.id, outlet_id=outlet.id).exists():
                OutletAccess.objects.create(
                    employee_id=mgr.id,
                    outlet_id=outlet.id,
                    permissions={"all": True},
                )

    # 2. Fill empty employee_code on existing employees
    alphabet = string.ascii_uppercase + string.digits
    existing_codes = set(
        Employee.objects.exclude(employee_code__isnull=True)
        .exclude(employee_code="")
        .values_list("employee_code", flat=True)
    )
    for emp in Employee.objects.all():
        if not emp.employee_code:
            while True:
                code = "EMP" + "".join(secrets.choice(alphabet) for _ in range(5))
                if code not in existing_codes:
                    existing_codes.add(code)
                    emp.employee_code = code
                    emp.save(update_fields=["employee_code"])
                    break


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("v1", "0063_seed_ultra_free_plan"),
    ]

    operations = [
        migrations.RunPython(backfill_manager_access_and_employee_codes, noop_reverse),
    ]
