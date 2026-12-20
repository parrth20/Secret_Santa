from django.contrib import admin
from django.http import HttpResponse
from django.urls import path

urlpatterns = [
    path("admin/", admin.site.urls),
    # nginx and the load balancer call this to check the app is up.
    path("healthz", lambda request: HttpResponse("ok")),
]
