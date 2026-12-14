from django.urls import path
from django.views.generic import RedirectView

from . import admin_views as v

app_name = "salon_admin"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="salon_admin:requests"), name="home"),
    path("login/", v.login_view, name="login"),
    path("logout/", v.logout_view, name="logout"),
    path("password-reset/", v.ResetView.as_view(), name="password_reset"),
    path("password-reset/sent/", v.ResetDoneView.as_view(), name="password_reset_done"),
    path("password-reset/<uidb64>/<token>/", v.ResetConfirmView.as_view(), name="password_reset_confirm"),
    path("password-reset/done/", v.ResetCompleteView.as_view(), name="password_reset_complete"),

    path("requests/", v.requests_list, name="requests"),
    path("requests/<int:pk>/status/", v.request_status, name="request_status"),

    path("services/", v.services_list, name="services"),
    path("content/", v.content_list, name="content"),
    path("details/", v.business, name="business"),
    path("photos/", v.photos_list, name="photos"),

    path("<str:kind>/new/", v.item_edit, name="item_new"),
    path("<str:kind>/<int:pk>/", v.item_edit, name="item_edit"),
    path("<str:kind>/<int:pk>/toggle/", v.item_toggle, name="item_toggle"),
    path("<str:kind>/<int:pk>/move/<str:direction>/", v.item_move, name="item_move"),
    path("<str:kind>/<int:pk>/delete/", v.item_delete, name="item_delete"),
]
