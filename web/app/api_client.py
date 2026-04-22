from typing import Any, Dict, Optional

import requests
from django.conf import settings


BACKEND_SESSION_COOKIE_KEY = "woofer_backend_sessionid"
BACKEND_CSRF_COOKIE_KEY = "woofer_backend_csrftoken"
BACKEND_ACCOUNT_KEY = "woofer_backend_account"
BACKEND_SURFACE_KEY = "woofer_backend_surface"


class WooferAPIError(Exception):
    def __init__(self, status_code: int, payload: Any):
        self.status_code = status_code
        self.payload = payload
        super().__init__(f"Woofer API Error {status_code}")


def _base_url() -> str:
    base = getattr(settings, "WOOFER_API_BASE_URL", "http://127.0.0.1:8000") or "http://127.0.0.1:8000"
    return base.rstrip("/")


def has_backend_session(request) -> bool:
    if request is None:
        return False
    return bool(request.session.get(BACKEND_SESSION_COOKIE_KEY))


def backend_access_available(request) -> bool:
    return has_backend_session(request) or bool(getattr(settings, "WOOFER_DEV_USER", ""))


def get_backend_account(request) -> Optional[Dict[str, Any]]:
    if request is None:
        return None
    account = request.session.get(BACKEND_ACCOUNT_KEY)
    if isinstance(account, dict):
        return account
    return None


def get_backend_surface(request) -> str:
    if request is None:
        return "adopter"
    surface = str(request.session.get(BACKEND_SURFACE_KEY) or "").strip().lower()
    if surface in {"adopter", "org"}:
        return surface
    return "adopter"


def set_backend_surface(request, surface: str) -> None:
    if request is None:
        return
    normalized = str(surface or "").strip().lower()
    request.session[BACKEND_SURFACE_KEY] = "org" if normalized == "org" else "adopter"
    request.session.modified = True


def clear_backend_auth(request) -> None:
    if request is None:
        return

    for key in (
        BACKEND_SESSION_COOKIE_KEY,
        BACKEND_CSRF_COOKIE_KEY,
        BACKEND_ACCOUNT_KEY,
        BACKEND_SURFACE_KEY,
    ):
        request.session.pop(key, None)
    request.session.modified = True


def _headers(*, token: Optional[str] = None, csrf_token: Optional[str] = None, include_dev_auth: bool = True) -> Dict[str, str]:
    headers: Dict[str, str] = {"Accept": "application/json"}
    dev_user = getattr(settings, "WOOFER_DEV_USER", "")
    if include_dev_auth and dev_user:
        headers["X-Woofer-Dev-User"] = dev_user
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if csrf_token:
        headers["X-CSRFToken"] = csrf_token
    return headers


def _cookies(request) -> Optional[Dict[str, str]]:
    if request is None:
        return None

    cookies: Dict[str, str] = {}
    sessionid = request.session.get(BACKEND_SESSION_COOKIE_KEY)
    csrftoken = request.session.get(BACKEND_CSRF_COOKIE_KEY)

    if sessionid:
        cookies["sessionid"] = sessionid
    if csrftoken:
        cookies["csrftoken"] = csrftoken

    return cookies or None


def _capture_backend_auth(request, response: requests.Response, *, account: Optional[Dict[str, Any]] = None) -> None:
    if request is None:
        return

    sessionid = response.cookies.get("sessionid")
    csrftoken = response.cookies.get("csrftoken")

    if sessionid:
        request.session[BACKEND_SESSION_COOKIE_KEY] = sessionid
    if csrftoken:
        request.session[BACKEND_CSRF_COOKIE_KEY] = csrftoken
    if account is not None:
        request.session[BACKEND_ACCOUNT_KEY] = account

    if sessionid or csrftoken or account is not None:
        request.session.modified = True


def _payload_account(payload: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(payload, dict):
        return None

    data = payload.get("data")
    if isinstance(data, dict):
        nested_user = data.get("user")
        if isinstance(nested_user, dict):
            return nested_user

        if "email" in data and ("first_name" in data or "user_id" in data):
            return data

    return None


def _backend_unreachable_payload(*, url: str, exc: Exception) -> Dict[str, Any]:
    return {
        "ok": False,
        "error": {
            "code": "BACKEND_UNREACHABLE",
            "message": "Backend API is unreachable.",
            "details": {
                "exception": exc.__class__.__name__,
                "text": str(exc),
                "url": url,
            },
        },
        "request_id": None,
        "timestamp": None,
    }


def _non_json_payload(*, text: str) -> Dict[str, Any]:
    return {
        "ok": False,
        "error": {
            "code": "NON_JSON_RESPONSE",
            "message": "API returned non-JSON",
            "details": {"text": text},
        },
        "request_id": None,
        "timestamp": None,
    }


def _request(
    method: str,
    path: str,
    *,
    request=None,
    token: Optional[str] = None,
    params: Optional[Any] = None,
    json_body: Optional[dict] = None,
    form_body: Optional[dict] = None,
    files: Optional[dict] = None,
    include_dev_auth: bool = True,
) -> tuple[requests.Response, Dict[str, Any]]:
    url = f"{_base_url()}{path}"
    csrf_token = None
    if method.upper() in {"POST", "PUT", "PATCH", "DELETE"} and request is not None:
        csrf_token = request.session.get(BACKEND_CSRF_COOKIE_KEY)

    effective_include_dev_auth = include_dev_auth and not has_backend_session(request)

    try:
        response = requests.request(
            method=method.upper(),
            url=url,
            headers=_headers(
                token=token,
                csrf_token=csrf_token,
                include_dev_auth=effective_include_dev_auth,
            ),
            cookies=_cookies(request),
            params=params,
            json=json_body,
            data=form_body,
            files=files,
            timeout=10,
        )
    except requests.RequestException as exc:
        raise WooferAPIError(502, _backend_unreachable_payload(url=url, exc=exc))

    try:
        payload: Any = response.json()
    except Exception:
        payload = _non_json_payload(text=response.text)

    if request is not None:
        _capture_backend_auth(request, response, account=_payload_account(payload))

    if response.status_code >= 400 or (isinstance(payload, dict) and payload.get("ok") is False):
        raise WooferAPIError(response.status_code, payload)

    return response, payload


def api_get(
    path: str,
    *,
    request=None,
    token: Optional[str] = None,
    params: Optional[Any] = None,
    include_dev_auth: bool = True,
) -> Dict[str, Any]:
    _, payload = _request(
        "GET",
        path,
        request=request,
        token=token,
        params=params,
        include_dev_auth=include_dev_auth,
    )
    return payload


def api_post(
    path: str,
    body: dict,
    *,
    request=None,
    token: Optional[str] = None,
    include_dev_auth: bool = True,
) -> Dict[str, Any]:
    _, payload = _request(
        "POST",
        path,
        request=request,
        token=token,
        json_body=body,
        include_dev_auth=include_dev_auth,
    )
    return payload


def api_post_multipart(
    path: str,
    *,
    form_body: dict,
    files: dict,
    request=None,
    token: Optional[str] = None,
    include_dev_auth: bool = True,
) -> Dict[str, Any]:
    _, payload = _request(
        "POST",
        path,
        request=request,
        token=token,
        form_body=form_body,
        files=files,
        include_dev_auth=include_dev_auth,
    )
    return payload


def api_put(
    path: str,
    json_body: dict,
    *,
    request=None,
    token: Optional[str] = None,
    include_dev_auth: bool = True,
) -> Dict[str, Any]:
    _, payload = _request(
        "PUT",
        path,
        request=request,
        token=token,
        json_body=json_body,
        include_dev_auth=include_dev_auth,
    )
    return payload


def api_delete(
    path: str,
    *,
    request=None,
    token: Optional[str] = None,
    include_dev_auth: bool = True,
) -> Dict[str, Any]:
    _, payload = _request(
        "DELETE",
        path,
        request=request,
        token=token,
        include_dev_auth=include_dev_auth,
    )
    return payload


def api_login(request, *, email: str, password: str) -> Dict[str, Any]:
    clear_backend_auth(request)
    _, payload = _request(
        "POST",
        "/api/v1/auth/login",
        request=request,
        json_body={"email": email, "password": password},
        include_dev_auth=False,
    )
    return payload


def api_signup(request, *, first_name: str, last_name: str, email: str, password: str) -> Dict[str, Any]:
    clear_backend_auth(request)
    _, payload = _request(
        "POST",
        "/api/v1/auth/signup",
        request=request,
        json_body={"first_name": first_name, "last_name": last_name, "email": email, "password": password},
        include_dev_auth=False,
    )
    return payload


def api_logout(request) -> Dict[str, Any]:
    try:
        _, payload = _request(
            "POST",
            "/api/v1/auth/logout",
            request=request,
            json_body={},
            include_dev_auth=False,
        )
    finally:
        clear_backend_auth(request)
    return payload


def api_org_login(request, *, email: str, password: str) -> Dict[str, Any]:
    clear_backend_auth(request)
    _, payload = _request(
        "POST",
        "/api/v1/org-auth/login",
        request=request,
        json_body={"email": email, "password": password},
        include_dev_auth=False,
    )
    return payload


def api_org_signup(
    request,
    *,
    first_name: str,
    last_name: str,
    email: str,
    password: str,
    organization_name: str,
    website_url: str = "",
    location: str = "",
) -> Dict[str, Any]:
    clear_backend_auth(request)
    _, payload = _request(
        "POST",
        "/api/v1/org-auth/signup",
        request=request,
        json_body={
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "password": password,
            "organization_name": organization_name,
            "website_url": website_url,
            "location": location,
        },
        include_dev_auth=False,
    )
    return payload
