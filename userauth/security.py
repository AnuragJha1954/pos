from django.db.models import Q
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import BasePermission

from v1.models import Employee, PlanAssignment


def get_user_company(user, employee=None):
    """Return the user's company (user.company or their Employee row's company)."""
    if not user or not getattr(user, 'is_authenticated', False):
        return None
    company = getattr(user, 'company', None)
    if company is not None:
        return company
    if employee is None:
        employee = Employee.objects.filter(user=user).select_related('company').first()
    return employee.company if employee else None


def get_company_active_plan_assignment(company):
    """
    Return the company's active PlanAssignment.
    Matches any assignment belonging to any user of that company with
    status='active' and valid_till >= timezone.localdate(), picking latest valid_till.
    """
    if not company:
        return None
    today = timezone.localdate()
    return (
        PlanAssignment.objects.filter(
            Q(user__company=company) | Q(user__employee__company=company),
            status='active',
            valid_till__gte=today,
        )
        .select_related('plan')
        .order_by('-valid_till', '-id')
        .first()
    )


def get_active_plan_assignment(user, employee=None):
    """Return active PlanAssignment for the user's company."""
    company = get_user_company(user, employee=employee)
    return get_company_active_plan_assignment(company)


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
    Allows access only to authenticated users whose company has an active and valid PlanAssignment.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        # If it's a superuser, bypass plan check
        if request.user.is_superuser:
            return True

        active_plan = get_active_plan_assignment(request.user)
        if not active_plan:
            raise exceptions.PermissionDenied(
                "Your subscription plan is expired or inactive. Please renew to continue using the API."
            )

        return True


class HasKOTAccess(BasePermission):
    """
    Allows access only if the user's company has KOT feature enabled.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_superuser:
            return True

        company = get_user_company(request.user)
        if company and company.has_kot:
            return True

        raise exceptions.PermissionDenied(
            "KOT is not enabled for this company. Please contact support."
        )
