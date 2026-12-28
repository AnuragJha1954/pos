import json
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from rest_framework.authtoken.models import Token

from userauth.company_resolver import URL_RECORD_KEYS, resolve_company_from_key
from userauth.security import get_company_active_plan_assignment, get_user_company

User = get_user_model()

PLAN_INACTIVE_MSG = "Your plan is inactive or expired. Please contact support."
PLAN_COMPANY_NOT_FOUND_MSG = "Company could not be identified for plan verification."

SKIP_PREFIXES = (
    "/admin/",
    "/apidocs/",
    "/static/",
    "/media/",
    "/v1/auth/",
    "/api/subscriptions/",
    "/v1/helpdesk/",
)

SKIP_EXACT_SUFFIXES = (
    "/kot-login/",
    "/kot/check-status/",
)


def _plan_error(code, message):
    return JsonResponse(
        {
            "error": True,
            "code": code,
            "message": message,
            "detail": message,
        },
        status=403,
    )


def _extract_auth_token_key(request):
    auth = request.headers.get("Authorization", "").strip()
    if not auth:
        return None
    parts = auth.split()
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2 and parts[0].lower() in ("token", "bearer"):
        return parts[1]
    return None


class NormalizeAuthTokenMiddleware(MiddlewareMixin):
    def process_request(self, request):
        auth = request.META.get("HTTP_AUTHORIZATION", "").strip()
        if not auth:
            return None
        parts = auth.split()
        if len(parts) == 2 and parts[0].lower() in ("token", "bearer"):
            request.META["HTTP_AUTHORIZATION"] = parts[1]
            request.__dict__.pop("headers", None)
        return None


def _resolve_company_from_body(request):
    """
    Inspect JSON body (only when content_type is application/json) to find a company.
    Returns (Company | None, bool_had_identifier).
    """
    content_type = (request.content_type or "").lower()
    if content_type != "application/json":
        return None, False

    try:
        raw_body = request.body
        if not raw_body:
            return None, False
        data = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, False

    if not isinstance(data, dict):
        return None, False

    path = request.path
    had_identifier = False

    body_keys = list(URL_RECORD_KEYS) + ["outlet", "item", "ptrn", "device_id"]
    for key in body_keys:
        if key in data and data[key] not in (None, ""):
            try:
                company, identified = resolve_company_from_key(key, data[key], path)
            except (ValueError, TypeError):
                return None, True
            had_identifier = had_identifier or identified
            if company is not None:
                return company, True

    # Check item_ids list (e.g., inventory mark-out-of-stock)
    item_ids = data.get("item_ids")
    if isinstance(item_ids, list) and item_ids:
        had_identifier = True
        for iid in item_ids:
            try:
                company, _ = resolve_company_from_key("item_id", iid, path)
            except (ValueError, TypeError):
                continue
            if company is not None:
                return company, True

    # Check items[].item_id (e.g., bulk-update order items, inventory restock)
    items = data.get("items")
    if isinstance(items, list) and items:
        for entry in items:
            if isinstance(entry, dict) and entry.get("item_id") not in (None, ""):
                had_identifier = True
                try:
                    company, _ = resolve_company_from_key("item_id", entry["item_id"], path)
                except (ValueError, TypeError):
                    continue
                if company is not None:
                    return company, True

    return None, had_identifier


class PlanCheckMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method == "OPTIONS":
            return None

        if getattr(request, "user", None) and request.user.is_authenticated and request.user.is_superuser:
            return None

        path = request.path
        if any(path.startswith(prefix) for prefix in SKIP_PREFIXES):
            return None
        if any(path.endswith(suffix) for suffix in SKIP_EXACT_SUFFIXES):
            return None

        # 1. Check token in Authorization header
        token_company = None
        has_token = False
        token_key = _extract_auth_token_key(request)
        if token_key:
            token_obj = Token.objects.select_related("user").filter(key=token_key).first()
            if token_obj:
                has_token = True
                if token_obj.user.is_superuser:
                    return None
                token_company = get_user_company(token_obj.user)
                if not token_company or not get_company_active_plan_assignment(token_company):
                    return _plan_error("PLAN_INACTIVE", PLAN_INACTIVE_MSG)

        # 2. Check record in URL kwargs, then JSON body if URL had none
        record_company = None
        had_url_identifier = False
        for key in URL_RECORD_KEYS:
            if key in view_kwargs:
                had_url_identifier = True
                try:
                    company, _ = resolve_company_from_key(key, view_kwargs[key], path)
                except (ValueError, TypeError):
                    company = None
                if company is not None:
                    record_company = company
                    break

        had_body_identifier = False
        if not had_url_identifier:
            record_company, had_body_identifier = _resolve_company_from_body(request)

        if record_company is not None:
            if not get_company_active_plan_assignment(record_company):
                return _plan_error("PLAN_INACTIVE", PLAN_INACTIVE_MSG)

        if not has_token and record_company is None:
            if had_url_identifier or had_body_identifier:
                # An ID was given but the record does not exist; let the view return its own error.
                return None
            return _plan_error("PLAN_COMPANY_NOT_FOUND", PLAN_COMPANY_NOT_FOUND_MSG)

        return None
