"""Let the frontend (on Amplify, a different domain) call this API from the browser.

Only origins listed in CORS_ALLOWED_ORIGINS get the CORS headers; everyone else is
blocked by the browser as usual. Answers the browser's OPTIONS "preflight" here,
before DRF, because preflights carry no login token and DRF would reply 401.
"""
from django.conf import settings
from django.http import HttpResponse


class CorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        allowed = origin in settings.CORS_ALLOWED_ORIGINS
        if allowed and request.method == "OPTIONS":
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response["Access-Control-Max-Age"] = "3600"
        response["Vary"] = "Origin"
        return response
