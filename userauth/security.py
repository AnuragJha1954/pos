from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import BasePermission
from rest_framework import exceptions
from django.utils import timezone
from v1.models import PlanAssignment, Employee


def get_active_plan_assignment(user, employee=None):
    """Return active PlanAssignment for the user or their company owner."""
    today = timezone.now().date()
    plan_assignment = PlanAssignment.objects.filter(
        user=user,
        status='active',
        valid_till__gte=today
    ).select_related('plan').first()

    if plan_assignment:
        return plan_assignment

    if employee is None:
        employee = Employee.objects.filter(user=user).select_related('company').first()

    if employee and employee.company:
        return PlanAssignment.objects.filter(
            user__company=employee.company,
            status='active',
            valid_till__gte=today
        ).select_related('plan').first()

    return None

class RawTokenAuthentication(TokenAuthentication):
    """
    Custom authentication class that allows the token to be sent directly
    in the Authorization header without the 'Token ' prefix.
    It checks both 'Token <key>' and '<key>' formats.
    """
    keyword = 'Token'

    def authenticate(self, request):
        auth = request.headers.get('Authorization')

        if not auth:
            return None

        # Split the header to see if it has the keyword
        auth_parts = auth.split()

        if len(auth_parts) == 1:
            # It's a raw token
            return self.authenticate_credentials(auth_parts[0])
        elif len(auth_parts) == 2 and auth_parts[0] == self.keyword:
            # It's a standard DRF Token
            return self.authenticate_credentials(auth_parts[1])
        else:
            # Invalid format
            return None

class IsAuthenticatedAndPlanActive(BasePermission):
    """
    Allows access only to authenticated users who have an active and valid PlanAssignment.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        # If it's a superuser, bypass plan check
        if request.user.is_superuser:
            return True

        # Check for active plan assignment
        today = timezone.now().date()
        has_active_plan = PlanAssignment.objects.filter(
            user=request.user,
            status='active',
            valid_till__gte=today
        ).exists()

        if not has_active_plan:
            raise exceptions.PermissionDenied("Your subscription plan is expired or inactive. Please renew to continue using the API.")

        return True

class HasKOTAccess(BasePermission):
    """
    Allows access only if the user's active plan has KOT feature enabled.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
            
        if request.user.is_superuser:
            return True

        active_plan_assignment = get_active_plan_assignment(request.user)

        if active_plan_assignment and active_plan_assignment.plan.has_kot:
            return True

        raise exceptions.PermissionDenied("Your current plan does not include Kitchen Display (KOT) access. Please upgrade.")
