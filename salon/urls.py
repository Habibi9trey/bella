from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("book/", views.book, name="book"),
    path("thanks/", views.thanks, name="thanks"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap"),
    path("photos/<int:pk>-<str:digest>-<str:size>.webp", views.photo, name="photo"),
    path("site.webmanifest", views.manifest, name="manifest"),
]
