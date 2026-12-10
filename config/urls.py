from django.urls import include, path

urlpatterns = [
    path("admin/", include("salon.admin_urls")),
    path("", include("salon.urls")),
]
