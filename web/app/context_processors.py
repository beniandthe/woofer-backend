from .api_client import (
    backend_access_available,
    get_backend_account,
    get_backend_surface,
    has_backend_session,
)


def woofer_shell(request):
    public_paths = {
        "/",
        "/login/",
        "/signup/",
        "/org/",
        "/org/login/",
        "/org/signup/",
        "/account/setup/",
    }

    account = get_backend_account(request)
    session_authenticated = has_backend_session(request)
    preview_mode = bool(not session_authenticated and backend_access_available(request))

    return {
        "woofer_shell": (
            "public"
            if request.path in public_paths
            else "org"
            if request.path.startswith("/org/app/")
            else "app"
        ),
        "woofer_is_authenticated": session_authenticated,
        "woofer_has_backend_access": backend_access_available(request),
        "woofer_preview_mode": preview_mode,
        "woofer_account": account,
        "woofer_surface": get_backend_surface(request),
    }
