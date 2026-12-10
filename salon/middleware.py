from django.conf import settings
from django.http import HttpResponsePermanentRedirect


class CanonicalHostMiddleware:
    """Redirect www.<domain> (and any other alias) to the main address."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = settings.CANONICAL_HOST
        if host:
            current = request.get_host().split(":")[0].lower()
            if current != host and current == f"www.{host}":
                scheme = "https" if not settings.DEBUG else request.scheme
                return HttpResponsePermanentRedirect(f"{scheme}://{host}{request.get_full_path()}")
        return self.get_response(request)


class NoIndexAdminMiddleware:
    """Admin pages must never be indexed by search engines."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/admin") or request.path.startswith("/thanks"):
            response["X-Robots-Tag"] = "noindex, nofollow"
            response["Cache-Control"] = "no-store"
        return response
