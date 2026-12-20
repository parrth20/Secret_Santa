from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.http import HttpResponse
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("exchange.api")),
    # nginx and the load balancer call this to check the app is up.
    path("healthz", lambda request: HttpResponse("ok")),
]

# Serves admin CSS/JS when DJANGO_DEBUG=1 (laptop). Returns nothing in production,
# where nginx serves static files.
urlpatterns += staticfiles_urlpatterns()
