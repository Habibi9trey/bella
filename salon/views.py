import json
import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from .forms import BookingForm
from .models import FAQ, BookingRequest, BusinessDetails, OpeningHours, Review, Service, Throttle

log = logging.getLogger(__name__)

# Gallery: labelled placeholders until real client photos are supplied (see README).
GALLERY = [
    ("knotless", "Knotless braids"), ("box", "Box braids"), ("cornrows", "Cornrows"),
    ("twists", "Twists"), ("kids", "Kids' styles"), ("knotless", "Knotless braids"),
    ("box", "Box braids"), ("cornrows", "Cornrows"),
]
GALLERY_FILTERS = [("knotless", "Knotless"), ("box", "Box braids"), ("cornrows", "Cornrows"),
                   ("twists", "Twists"), ("kids", "Kids")]


def client_ip(request):
    # Only trust X-Forwarded-For when the host's proxy sets it (TRUST_X_FORWARDED_FOR=true).
    if settings.TRUST_X_FORWARDED_FOR:
        fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if fwd:
            parts = [p.strip() for p in fwd.split(",") if p.strip()]
            if parts:
                return parts[0] if settings.X_FORWARDED_FOR_CLIENT == "first" else parts[-1]
    return request.META.get("REMOTE_ADDR", "") or "unknown"


def structured_data(biz, hours):
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    data = {
        "@context": "https://schema.org",
        "@type": "HairSalon",
        "name": "Bella's Hair Braiding",
        "url": settings.SITE_URL + "/",
        "image": settings.SITE_URL + "/static/salon/img/og-image.jpg",
        "logo": settings.SITE_URL + "/static/salon/img/bellas-profile-picture-512.png",
        "telephone": biz.phone,
        "email": biz.email,
        "address": {
            "@type": "PostalAddress",
            "streetAddress": biz.address,
            "addressLocality": biz.city,
            **({"postalCode": biz.postcode} if biz.postcode else {}),
        },
        "sameAs": [u for u in [biz.instagram, biz.tiktok, biz.facebook, biz.google_business_url] if u],
    }
    specs = [
        {"@type": "OpeningHoursSpecification", "dayOfWeek": day_names[h.day],
         "opens": h.opens.strftime("%H:%M"), "closes": h.closes.strftime("%H:%M")}
        for h in hours if h.is_open and h.opens and h.closes
    ]
    if specs:
        data["openingHoursSpecification"] = specs
    # Escape "<" so the JSON can never close the <script> tag it sits in.
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def page_context(request, form=None, thanks=None):
    biz = BusinessDetails.load()
    hours = list(OpeningHours.objects.all())
    services = list(Service.objects.filter(is_visible=True))
    reviews = list(Review.objects.filter(is_visible=True))
    open_days = sorted(OpeningHours.open_weekdays())
    return {
        "services": services,
        "faqs": FAQ.objects.filter(is_visible=True),
        "reviews": reviews,
        "hours": hours,
        "gallery": GALLERY,
        "gallery_filters": GALLERY_FILTERS,
        "form": form or BookingForm(),
        "thanks": thanks,
        "min_date": BookingForm.earliest_date().isoformat(),
        "max_date": BookingForm.latest_date().isoformat(),
        "open_days": ",".join(str(d) for d in open_days),
        "structured_data": structured_data(biz, hours),
        "site_url": settings.SITE_URL,
    }


@require_GET
def home(request):
    return render(request, "salon/home.html", page_context(request))


def notify_owner(req, biz):
    body = render_to_string("salon/email/new_request.txt", {"r": req, "biz": biz,
                                                             "admin_url": settings.SITE_URL + reverse("salon_admin:requests")})
    msg = EmailMessage(
        subject=f"New booking request: {req.name}, {req.service_name}, {req.date:%a %-d %b}",
        body=body, to=[biz.email],
    )
    try:
        msg.send()
    except Exception:  # the request is saved either way; the owner also sees it in the admin area
        log.exception("Could not send booking email for request %s", req.pk)


@require_http_methods(["POST"])
def book(request):
    ip = client_ip(request)
    form = BookingForm(request.POST, ip=ip)
    if form.is_valid():
        req = form.save()
        Throttle.hit(f"book:{ip}")
        notify_owner(req, BusinessDetails.load())
        request.session["thanks"] = {
            "name": req.first_name, "service": req.service_name,
            "date": f"{req.date:%a %-d %b}", "time": req.get_time_of_day_display(),
        }
        return redirect(reverse("thanks") + "#book")
    if any(e.code == "spam" for e in form.non_field_errors().as_data()):
        # Bots get the same thank-you page and nothing is saved.
        request.session["thanks"] = {"name": "", "service": "", "date": "", "time": ""}
        return redirect(reverse("thanks") + "#book")
    return render(request, "salon/home.html", page_context(request, form=form), status=400)


@require_GET
def thanks(request):
    data = request.session.pop("thanks", None)
    if not data:
        return redirect(reverse("home") + "#book")
    return render(request, "salon/home.html", page_context(request, thanks=data))


@require_GET
def robots_txt(request):
    lines = ["User-agent: *", "Disallow: /admin/", "Disallow: /thanks/", "", f"Sitemap: {settings.SITE_URL}/sitemap.xml"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


@require_GET
def sitemap_xml(request):
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{settings.SITE_URL}/</loc><changefreq>weekly</changefreq></url>\n"
        "</urlset>\n"
    )
    return HttpResponse(xml, content_type="application/xml")
