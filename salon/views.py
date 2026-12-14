import json
import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from .forms import BookingForm
from .models import (FAQ, GALLERY_STYLES, BookingRequest, BusinessDetails, GalleryPhoto, OpeningHours, Review,
                     Service, Throttle)

log = logging.getLogger(__name__)

GALLERY_FIELDS = ["id", "style", "caption", "digest", "width", "height", "position"]


def client_ip(request):
    # Only trust X-Forwarded-For when the host's proxy sets it (TRUST_X_FORWARDED_FOR=true).
    if settings.TRUST_X_FORWARDED_FOR:
        fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if fwd:
            parts = [p.strip() for p in fwd.split(",") if p.strip()]
            if parts:
                return parts[0] if settings.X_FORWARDED_FOR_CLIENT == "first" else parts[-1]
    return request.META.get("REMOTE_ADDR", "") or "unknown"


def structured_data(biz, hours, services, faqs, gallery):
    """JSON-LD for search engines: the salon, its price list, opening hours and FAQs.
    Placeholder values like [CITY] are left out so Google never shows them."""
    from .models import is_placeholder

    base = settings.SITE_URL
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    real = lambda v: v if not is_placeholder(v) else None  # noqa: E731
    salon = {
        "@type": "HairSalon",
        "@id": base + "/#salon",
        "name": "Bella's Hair Braiding",
        "description": "Friendly African hair braiding salon: knotless braids, box braids, cornrows, "
                       "twists and kids' styles at prices that make sense.",
        "slogan": "Braids that last, prices that make sense.",
        "url": base + "/",
        "image": [base + static("salon/img/og-image.jpg")] + [base + p.large_url for p in gallery[:6]],
        "logo": base + static("salon/img/bellas-profile-picture-512.png"),
        "sameAs": [u for u in [biz.instagram, biz.tiktok, biz.facebook, biz.google_business_url] if u],
        "knowsAbout": ["Knotless braids", "Box braids", "Cornrows", "Twists", "Kids' braids"],
    }
    for key, value in [("telephone", real(biz.phone)), ("email", real(biz.email))]:
        if value:
            salon[key] = value
    address = {k: v for k, v in [("streetAddress", real(biz.address)), ("addressLocality", real(biz.city)),
                                  ("postalCode", real(biz.postcode))] if v}
    if address:
        salon["address"] = {"@type": "PostalAddress", **address}
        if biz.city_ready:
            salon["areaServed"] = {"@type": "City", "name": biz.city}
    priced = [s for s in services if s.price_number]
    if priced:
        cheapest = min(priced, key=lambda s: float(s.price_number))
        salon["priceRange"] = f"From {cheapest.price}"
    if services:
        salon["hasOfferCatalog"] = {
            "@type": "OfferCatalog",
            "name": "Braiding styles and prices",
            "itemListElement": [
                {"@type": "Offer",
                 "itemOffered": {"@type": "Service", "name": s.name, "description": s.description},
                 **({"priceSpecification": {"@type": "PriceSpecification", "minPrice": s.price_number,
                                            "price": s.price_number, "priceCurrency": currency(s.price)}}
                    if s.price_number else {})}
                for s in services
            ],
        }
    specs = [
        {"@type": "OpeningHoursSpecification", "dayOfWeek": day_names[h.day],
         "opens": h.opens.strftime("%H:%M"), "closes": h.closes.strftime("%H:%M")}
        for h in hours if h.is_open and h.opens and h.closes
    ]
    if specs:
        salon["openingHoursSpecification"] = specs
    salon = {k: v for k, v in salon.items() if v}

    graph = [
        {"@type": "WebSite", "@id": base + "/#website", "url": base + "/", "name": "Bella's Hair Braiding",
         "publisher": {"@id": base + "/#salon"}},
        salon,
    ]
    answered = [f for f in faqs if not is_placeholder(f.answer) and not f.is_draft]
    if answered:
        graph.append({
            "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": f.question,
                            "acceptedAnswer": {"@type": "Answer", "text": f.answer}} for f in answered],
        })
    data = {"@context": "https://schema.org", "@graph": graph}
    # Escape "<" so the JSON can never close the <script> tag it sits in.
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def currency(price):
    """Best guess at the ISO currency code from the price text."""
    for sign, code in [("£", "GBP"), ("€", "EUR"), ("$", "USD"), ("₦", "NGN"), ("GH₵", "GHS"), ("R", "ZAR")]:
        if sign in price:
            return code
    return settings.DEFAULT_CURRENCY


def page_context(request, form=None, thanks=None):
    biz = BusinessDetails.load()
    hours = list(OpeningHours.objects.all())
    services = list(Service.objects.filter(is_visible=True))
    reviews = list(Review.objects.filter(is_visible=True))
    faqs = list(FAQ.objects.filter(is_visible=True))
    # Only the fields the page needs: the image bytes stay in the database until requested.
    gallery = list(GalleryPhoto.objects.filter(is_visible=True).only(*GALLERY_FIELDS))
    used = {p.style for p in gallery}
    open_days = sorted(OpeningHours.open_weekdays())
    return {
        "services": services,
        "faqs": faqs,
        "reviews": reviews,
        "hours": hours,
        "gallery": gallery,
        "gallery_filters": [(k, label) for k, label in GALLERY_STYLES if k in used] if len(used) > 1 else [],
        "form": form or BookingForm(),
        "thanks": thanks,
        "min_date": BookingForm.earliest_date().isoformat(),
        "max_date": BookingForm.latest_date().isoformat(),
        "open_days": ",".join(str(d) for d in open_days),
        "structured_data": structured_data(biz, hours, services, faqs, gallery),
        "from_price": min((s for s in services if s.price_number), key=lambda s: float(s.price_number)).price
        if any(s.price_number for s in services) else "",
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
    from xml.sax.saxutils import escape

    base = settings.SITE_URL
    photos = GalleryPhoto.objects.filter(is_visible=True).only(*GALLERY_FIELDS)
    images = "".join(
        f"<image:image><image:loc>{escape(base + p.large_url)}</image:loc></image:image>" for p in photos
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
        f"  <url><loc>{base}/</loc><changefreq>weekly</changefreq>{images}</url>\n"
        "</urlset>\n"
    )
    return HttpResponse(xml, content_type="application/xml")


SIZE_FIELD = {"l": "large", "s": "small"}


@require_GET
def photo(request, pk, digest, size):
    """Serve a gallery photo from the database. The digest is in the URL, so each
    version can be cached for a year; a new upload gets a new URL."""
    field = SIZE_FIELD.get(size)
    if not field:
        raise Http404
    row = GalleryPhoto.objects.filter(pk=pk, digest=digest, is_visible=True).values_list(field, flat=True).first()
    if row is None:
        raise Http404
    resp = HttpResponse(bytes(row), content_type="image/webp")
    resp["Cache-Control"] = "public, max-age=31536000, immutable"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp



@require_GET
def manifest(request):
    data = {
        "name": "Bella's Hair Braiding",
        "short_name": "Bella's",
        "start_url": "/",
        "display": "browser",
        "background_color": "#FBF7F3",
        "theme_color": "#FBF7F3",
        "icons": [
            {"src": static("salon/img/bellas-profile-picture-180.png"), "sizes": "180x180", "type": "image/png"},
            {"src": static("salon/img/bellas-profile-picture-512.png"), "sizes": "512x512", "type": "image/png"},
        ],
    }
    return HttpResponse(json.dumps(data), content_type="application/manifest+json")
