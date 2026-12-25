"""Serves the built React application when SERVE_FRONTEND is on (single-service deployment)."""
from django.conf import settings
from django.http import FileResponse
from django.views.decorators.http import require_safe


@require_safe
def index(request):
    response = FileResponse(open(settings.FRONTEND_DIST / "index.html", "rb"), content_type="text/html")
    response["Cache-Control"] = "no-cache"
    return response
