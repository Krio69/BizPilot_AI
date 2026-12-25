from django.conf import settings

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.DEBUG:
            response.setdefault("Content-Security-Policy", CSP)
            response.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=(), payment=()")
            if request.path.startswith("/api/"):
                response.setdefault("Cache-Control", "no-store")
        return response
