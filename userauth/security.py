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
    in the Authorization header without a prefix, or with 'Token ' / 'Bearer '
    in any letter case.
    """
    keyword = 'Token'

    def authenticate(self, request):
        auth = request.headers.get('Authorization')

        if not auth:
            return None

        auth_parts = auth.split()

        if len(auth_parts) == 1:
            return self.authenticate_credentials(auth_parts[0])
        elif len(auth_parts) == 2 and auth_parts[0].lower() in ('token', 'bearer'):
            return self.authenticate_credentials(auth_parts[1])
        else:
            return None


class OptionalTokenAuthentication(RawTokenAuthentication):
    """
    Accepts a valid token if provided, but treats missing or invalid tokens
    as unauthenticated rather than raising 401.
    """
    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except exceptions.AuthenticationFailed:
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


EMPLOYEE_INACTIVE_MSG = "Your account is deactivated. Please contact your manager."
COMPANY_MISMATCH_MSG = "You do not have access to this data."
MANAGER_ONLY_MSG = "Only a manager can do this."


def _structured_permission_denied(code, message):
    return exceptions.PermissionDenied(
        {
            "error": True,
            "code": code,
            "message": message,
            "detail": message,
        }
    )


class IsCompanyStaff(BasePermission):
    """
    Requires an authenticated, active user belonging to a company, and ensures
    every record referenced in the request belongs to that company.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_superuser:
            return True

        employee = Employee.objects.filter(user=request.user).select_related('company').first()
        if not request.user.is_active or (employee is not None and not employee.is_active):
            raise _structured_permission_denied("EMPLOYEE_INACTIVE", EMPLOYEE_INACTIVE_MSG)

        user_company = get_user_company(request.user, employee=employee)
        if user_company is None:
            raise _structured_permission_denied("COMPANY_MISMATCH", COMPANY_MISMATCH_MSG)

        from userauth.company_resolver import resolve_all_companies_from_request
        for company in resolve_all_companies_from_request(request):
            if company.id != user_company.id:
                raise _structured_permission_denied("COMPANY_MISMATCH", COMPANY_MISMATCH_MSG)

        return True


class IsCompanyManager(IsCompanyStaff):
    """
    Requires IsCompanyStaff plus manager role (on Employee or user).
    """
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        if request.user.is_superuser:
            return True

        employee = Employee.objects.filter(user=request.user).first()
        role = (employee.role if employee is not None else getattr(request.user, 'role', None)) or ""
        if role.strip().lower() != "manager":
            raise _structured_permission_denied("MANAGER_ONLY", MANAGER_ONLY_MSG)

        return True
