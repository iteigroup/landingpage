from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.views.static import serve
from events import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("media/<path:path>", serve, {"document_root": settings.MEDIA_ROOT}),
    path("", views.page),
    path("<slug:slug>", views.page),
    path("<slug:slug>/<str:action>", views.page),
]
