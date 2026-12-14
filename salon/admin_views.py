"""The owner's admin area at /admin/. Every view needs a signed-in staff user."""
from functools import wraps
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import views as auth_views
from django.db import transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import (
    BusinessForm, EmailLoginForm, FAQForm, GalleryPhotoForm, HoursFormSet, ReviewForm, ServiceForm, StatusForm,
)
from .models import (FAQ, STYLE_PHOTOS, BookingRequest, BusinessDetails, GalleryPhoto, OpeningHours, Review,
                     Service, Throttle)
from .views import GALLERY_FIELDS
from .views import client_ip

SAVED = "Saved. The site is updated."


def staff_required(view):
    @wraps(view)
    @never_cache
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('salon_admin:login')}?next={quote(request.get_full_path())}")
        if not request.user.is_staff:
            return HttpResponseForbidden("This account can't use the admin area.")
        return view(request, *args, **kwargs)
    return wrapper


def new_count():
    return BookingRequest.objects.filter(status=BookingRequest.Status.NEW).count()


def render_admin(request, template, ctx, current, status=200):
    ctx.update({"current": current, "new_count": new_count()})
    return render(request, f"salon/admin/{template}", ctx, status=status)


# ---------- Sign in / out / reset ----------

@never_cache
def login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("salon_admin:requests")
    form = EmailLoginForm(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        ip = client_ip(request)
        keys = [f"login:{email}", f"login-ip:{ip}"]
        mins = settings.LOGIN_LOCKOUT_MINUTES
        if any(Throttle.count(k, mins) >= settings.LOGIN_MAX_ATTEMPTS for k in keys):
            error = f"Too many tries. For your safety, sign-in is paused for {mins} minutes. You can reset your password instead."
        else:
            user = authenticate(request, username=email, password=form.cleaned_data["password"])
            if user is not None and user.is_staff:
                Throttle.clear(f"login:{email}")
                login(request, user)
                nxt = request.GET.get("next", "")
                if url_has_allowed_host_and_scheme(nxt, {request.get_host()}, require_https=request.is_secure()) and nxt.startswith("/admin"):
                    return redirect(nxt)
                return redirect("salon_admin:requests")
            for k in keys:
                Throttle.hit(k)
            error = "That email and password don't match. Try again or reset your password."
    return render(request, "salon/admin/login.html",
                  {"form": form, "error": error, "max_attempts": settings.LOGIN_MAX_ATTEMPTS,
                   "lockout": settings.LOGIN_LOCKOUT_MINUTES},
                  status=400 if error else 200)


@require_POST
def logout_view(request):
    logout(request)
    return redirect("salon_admin:login")


class ResetView(auth_views.PasswordResetView):
    template_name = "salon/admin/password_reset.html"
    email_template_name = "salon/email/password_reset.txt"
    subject_template_name = "salon/email/password_reset_subject.txt"
    success_url = reverse_lazy("salon_admin:password_reset_done")

    def post(self, request, *args, **kwargs):
        key = f"reset:{client_ip(request)}"
        if Throttle.count(key, 60) >= 5:
            return redirect("salon_admin:password_reset_done")
        Throttle.hit(key)
        return super().post(request, *args, **kwargs)


class ResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "salon/admin/password_reset_done.html"


class ResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "salon/admin/password_reset_confirm.html"
    success_url = reverse_lazy("salon_admin:password_reset_complete")


class ResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = "salon/admin/password_reset_complete.html"


# ---------- Booking requests ----------

def whatsapp_reply_url(req, biz):
    number = biz.client_whatsapp_digits(req.phone)
    msg = (f"Hi {req.first_name}, it's Bella's! Thanks for your booking request for "
           f"{req.service_name.lower()} on {req.date:%a %-d %b} ({req.get_time_of_day_display().lower()}). ")
    return f"https://wa.me/{number}?text={quote(msg)}"


@staff_required
def requests_list(request):
    # Keep the 12-month retention promise without a paid scheduled job: tidy up whenever
    # the owner checks requests (the build script also does it on every deploy).
    BookingRequest.purge_old(settings.BOOKING_RETENTION_DAYS)
    Throttle.purge()
    status = request.GET.get("status", "")
    qs = BookingRequest.objects.all()
    if status in BookingRequest.Status.values:
        qs = qs.filter(status=status)
    biz = BusinessDetails.load()
    items = [(r, whatsapp_reply_url(r, biz)) for r in qs[:200]]
    return render_admin(request, "requests.html", {
        "items": items, "status": status, "statuses": BookingRequest.Status.choices,
        "retention_days": settings.BOOKING_RETENTION_DAYS,
    }, "requests")


@staff_required
@require_POST
def request_status(request, pk):
    r = get_object_or_404(BookingRequest, pk=pk)
    form = StatusForm(request.POST)
    if form.is_valid():
        r.status = form.cleaned_data["status"]
        r.save(update_fields=["status"])
        messages.success(request, f"{r.name}'s request is now marked {r.get_status_display()}.")
    back = request.POST.get("back", "")
    return redirect(reverse("salon_admin:requests") + (f"?status={back}" if back in BookingRequest.Status.values else "") + f"#r{pk}")


# ---------- Services, FAQs, reviews (shared list/edit logic) ----------

KINDS = {
    "services": {"model": Service, "form": ServiceForm, "one": "service", "list": "salon_admin:services"},
    "faqs": {"model": FAQ, "form": FAQForm, "one": "question", "list": "salon_admin:content"},
    "reviews": {"model": Review, "form": ReviewForm, "one": "review", "list": "salon_admin:content"},
    "photos": {"model": GalleryPhoto, "form": GalleryPhotoForm, "one": "photo", "list": "salon_admin:photos"},
}


def kind_or_404(kind):
    if kind not in KINDS:
        raise Http404
    return KINDS[kind]


@staff_required
def services_list(request):
    return render_admin(request, "services.html", {"items": Service.objects.all()}, "services")


@staff_required
def content_list(request):
    return render_admin(request, "content.html", {
        "faqs": FAQ.objects.all(), "reviews": Review.objects.all(),
    }, "content")


@staff_required
def item_edit(request, kind, pk=None):
    if kind == "photos":
        return photo_edit(request, pk)
    k = kind_or_404(kind)
    obj = get_object_or_404(k["model"], pk=pk) if pk else None
    form = k["form"](request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        if hasattr(item, "is_draft"):
            item.is_draft = False  # the owner has now checked the wording
        item.save()
        messages.success(request, SAVED)
        return redirect(k["list"])
    current = "services" if kind == "services" else "content"
    return render_admin(request, "edit.html", {
        "form": form, "obj": obj, "kind": kind, "one": k["one"], "back": k["list"],
        "style_photos": STYLE_PHOTOS[1:],
    }, current, status=400 if request.method == "POST" else 200)


# ---------- Gallery photos ----------

@staff_required
def photos_list(request):
    items = GalleryPhoto.objects.only(*GALLERY_FIELDS, "is_visible")
    return render_admin(request, "photos.html", {"items": items, "limit": GalleryPhoto.LIMIT}, "photos")


def photo_edit(request, pk=None):
    obj = get_object_or_404(GalleryPhoto.objects.defer("large", "small"), pk=pk) if pk else None
    form = GalleryPhotoForm(request.POST or None, request.FILES or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, SAVED)
        return redirect("salon_admin:photos")
    return render_admin(request, "photo_edit.html", {"form": form, "obj": obj}, "photos",
                        status=400 if request.method == "POST" else 200)


@staff_required
@require_POST
def item_toggle(request, kind, pk):
    k = kind_or_404(kind)
    obj = get_object_or_404(k["model"].objects.only("pk", "is_visible"), pk=pk)
    obj.is_visible = not obj.is_visible
    obj.save(update_fields=["is_visible"])
    messages.success(request, SAVED)
    return redirect(reverse(k["list"]) + f"#{kind}-{pk}")


@staff_required
@require_POST
def item_move(request, kind, pk, direction):
    k = kind_or_404(kind)
    obj = get_object_or_404(k["model"].objects.only("pk"), pk=pk)
    with transaction.atomic():
        obj.move(-1 if direction == "up" else 1)
    messages.success(request, SAVED)
    return redirect(reverse(k["list"]) + f"#{kind}-{pk}")


@staff_required
@require_POST
def item_delete(request, kind, pk):
    k = kind_or_404(kind)
    obj = get_object_or_404(k["model"], pk=pk)
    obj.delete()
    messages.success(request, f"Deleted. The {k['one']} is no longer on the site.")
    return redirect(k["list"])


# ---------- Business details ----------

@staff_required
def business(request):
    biz = BusinessDetails.load()
    for day, _ in OpeningHours.DAYS:
        OpeningHours.objects.get_or_create(day=day)
    form = BusinessForm(request.POST or None, instance=biz)
    hours = HoursFormSet(request.POST or None, queryset=OpeningHours.objects.all(), prefix="hours")
    if request.method == "POST" and form.is_valid() and hours.is_valid():
        with transaction.atomic():
            form.save()
            hours.save()
        messages.success(request, SAVED)
        return redirect("salon_admin:business")
    return render_admin(request, "business.html", {"form": form, "hours": hours}, "business",
                        status=400 if request.method == "POST" else 200)
