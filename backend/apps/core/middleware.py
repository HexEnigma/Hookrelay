# Applied to every response. The strict Content-Security-Policy only allows our own scripts, which
# limits the damage of any XSS bug. Swagger UI and the Django admin load their own assets, so they
# are exempt.
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)
RELAXED_PREFIXES = ('/api/docs', '/admin')


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not request.path.startswith(RELAXED_PREFIXES):
            response.headers.setdefault('Content-Security-Policy', CSP)
        response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        response.headers.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
        return response
