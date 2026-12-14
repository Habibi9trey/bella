"""Tests for the acceptance checks in the design brief.
Run: .venv/bin/python manage.py test salon
"""
import re
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import FAQ, BookingRequest, BusinessDetails, OpeningHours, Review, Service

STATIC = Path(settings.BASE_DIR) / "salon" / "static" / "salon"
TEMPLATES = Path(settings.BASE_DIR) / "salon" / "templates"


def future(days=3, weekday=None):
    d = timezone.localdate() + timedelta(days=days)
    if weekday is not None:
        while d.weekday() != weekday:
            d += timedelta(days=1)
    return d


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class BookingTests(TestCase):
    def setUp(self):
        self.svc = Service.objects.get(name="Box braids")

    def data(self, **kw):
        d = {"name": "Amara Johnson", "phone": "07700 900123", "service": self.svc.pk, "who": "me",
             "date": future().isoformat(), "time_of_day": "morning", "notes": "Mid-back", "website": ""}
        d.update(kw)
        return d

    def test_book_now_buttons_open_the_form(self):
        html = self.client.get("/").content.decode()
        self.assertGreaterEqual(html.count('href="#book" data-book'), 4)  # header, hero, price band, footer
        self.assertIn('id="booking-form"', html)

    def test_book_this_style_preselects_service(self):
        html = self.client.get(f"/?service={self.svc.pk}").content.decode()
        self.assertRegex(html, rf'<option value="{self.svc.pk}"[^>]*selected>Box braids')
        self.assertIn(f'href="?service={self.svc.pk}#book" data-service="{self.svc.pk}"', html)

    def test_request_saved_emailed_and_thanked(self):
        r = self.client.post("/book/", self.data())
        self.assertRedirects(r, "/thanks/#book", fetch_redirect_response=False)
        req = BookingRequest.objects.get()
        self.assertEqual((req.service_name, req.status, req.phone_digits), ("Box braids", "new", "07700900123"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["hello@bellashairbraiding.com"])
        self.assertIn("Amara Johnson", mail.outbox[0].body)
        html = self.client.get("/thanks/").content.decode()
        self.assertIn("Thanks, Amara!", html)
        self.assertIn("within [REPLY TIME]", html)
        self.assertIn("Message us on WhatsApp", html)

    def test_rejects_missing_fields_with_clear_messages(self):
        r = self.client.post("/book/", {"website": ""})
        self.assertEqual(r.status_code, 400)
        html = r.content.decode()
        for msg in ["Please tell us your name.", "Please enter a phone number we can reach you on.",
                    "Please choose a style.", "Please choose who the appointment is for.",
                    "Please pick a date.", "Please choose a time of day."]:
            self.assertIn(msg, html)
        self.assertFalse(BookingRequest.objects.exists())

    def test_rejects_past_and_today(self):
        for d in [timezone.localdate() - timedelta(days=1), timezone.localdate()]:
            r = self.client.post("/book/", self.data(date=d.isoformat()))
            self.assertContains(r, "Please pick a date from tomorrow onwards.", status_code=400)

    def test_rejects_closed_days(self):
        OpeningHours.objects.filter(day=0).update(is_open=False)  # Monday
        r = self.client.post("/book/", self.data(date=future(weekday=0).isoformat()))
        self.assertContains(r, "closed on Mondays", status_code=400)

    def test_child_needs_age(self):
        r = self.client.post("/book/", self.data(who="child"))
        self.assertContains(r, "Please tell us how old your child is.", status_code=400)
        r = self.client.post("/book/", self.data(who="child", child_age="7"))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(BookingRequest.objects.get().child_age, 7)

    def test_hidden_service_cannot_be_booked(self):
        self.svc.is_visible = False
        self.svc.save()
        r = self.client.post("/book/", self.data())
        self.assertContains(r, "Please choose a style from the list.", status_code=400)

    def test_honeypot_saves_nothing(self):
        r = self.client.post("/book/", self.data(website="http://spam.example"))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(BookingRequest.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_repeated_requests_from_one_phone_are_limited(self):
        for _ in range(settings.BOOKING_LIMIT_PER_PHONE):
            self.assertEqual(self.client.post("/book/", self.data()).status_code, 302)
        r = self.client.post("/book/", self.data(phone="+44 7700-900-123"))
        self.assertContains(r, "already had a few requests from this number", status_code=400)
        self.assertEqual(BookingRequest.objects.count(), settings.BOOKING_LIMIT_PER_PHONE)

    def test_csrf_required(self):
        from django.test import Client
        r = Client(enforce_csrf_checks=True).post("/book/", self.data())
        self.assertEqual(r.status_code, 403)

    def test_old_requests_are_purged(self):
        old = BookingRequest.objects.create(name="Old", phone="0123456789", service=self.svc, who="me",
                                            date=timezone.localdate(), time_of_day="morning")
        BookingRequest.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=366))
        BookingRequest.objects.create(name="New", phone="0123456789", service=self.svc, who="me",
                                      date=timezone.localdate(), time_of_day="morning")
        from django.core.management import call_command
        call_command("purge_old_requests", stdout=open("/dev/null", "w"))
        self.assertEqual(list(BookingRequest.objects.values_list("name", flat=True)), ["New"])


class AdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("owner@example.test", "owner@example.test",
                                                         "a-long-test-password", is_staff=True)

    def login(self):
        return self.client.post("/admin/login/", {"email": "Owner@Example.test", "password": "a-long-test-password"})

    def test_admin_pages_need_sign_in(self):
        for url in ["/admin/requests/", "/admin/services/", "/admin/details/", "/admin/content/",
                    "/admin/services/new/", f"/admin/services/{Service.objects.first().pk}/"]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertTrue(r["Location"].startswith("/admin/login/"), url)
        r = self.client.post(f"/admin/services/{Service.objects.first().pk}/toggle/")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Service.objects.first().is_visible)

    def test_non_staff_refused(self):
        get_user_model().objects.create_user("x@example.test", "x@example.test", "a-long-test-password")
        self.client.post("/admin/login/", {"email": "x@example.test", "password": "a-long-test-password"})
        self.assertEqual(self.client.get("/admin/requests/").status_code, 302)

    def test_admin_is_noindex(self):
        r = self.client.get("/admin/login/")
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")
        self.assertContains(r, '<meta name="robots" content="noindex, nofollow">')
        self.assertIn("Disallow: /admin/", self.client.get("/robots.txt").content.decode())

    def test_sign_in_attempts_limited(self):
        for _ in range(settings.LOGIN_MAX_ATTEMPTS):
            self.client.post("/admin/login/", {"email": "owner@example.test", "password": "wrong"})
        r = self.login()
        self.assertContains(r, "Too many tries", status_code=400)
        self.assertEqual(self.client.get("/admin/requests/").status_code, 302)

    def test_add_edit_hide_reorder_service_shows_at_once(self):
        self.assertEqual(self.login().status_code, 302)
        r = self.client.post("/admin/services/new/", {"name": "Faux locs", "description": "Light locs.",
                                                      "price": "£150", "duration": "5 hours", "is_visible": "on"})
        self.assertRedirects(r, "/admin/services/")
        self.assertContains(self.client.get("/"), "Faux locs")
        s = Service.objects.get(name="Faux locs")
        self.client.post(f"/admin/services/{s.pk}/", {"name": "Faux locs", "description": "Light locs.",
                                                      "price": "£140", "duration": "5 hours", "is_visible": "on"})
        self.assertContains(self.client.get("/"), "From £140")
        self.client.post(f"/admin/services/{s.pk}/move/up/")
        names = list(Service.objects.values_list("name", flat=True))
        self.assertEqual(names[-2:], ["Faux locs", "Kids' styles"])
        self.client.post(f"/admin/services/{s.pk}/toggle/")
        self.assertNotContains(self.client.get("/"), "Faux locs")

    def test_change_price_phone_and_hours_without_code(self):
        self.login()
        biz = BusinessDetails.load()
        data = {f: getattr(biz, f) for f in ["phone", "whatsapp", "country_code", "email", "reply_time", "address",
                                             "city", "postcode", "parking", "owner_name", "about",
                                             "instagram", "tiktok", "facebook", "google_business_url"]}
        data.update({"phone": "0161 496 0000", "whatsapp": "44 7700 900999", "city": "Manchester",
                     "hours-TOTAL_FORMS": "7", "hours-INITIAL_FORMS": "7",
                     "hours-MIN_NUM_FORMS": "0", "hours-MAX_NUM_FORMS": "1000"})
        for i, h in enumerate(OpeningHours.objects.all()):
            data[f"hours-{i}-id"] = h.pk
            if h.day != 6:
                data[f"hours-{i}-is_open"] = "on"
                data[f"hours-{i}-opens"] = "09:00"
                data[f"hours-{i}-closes"] = "18:00"
        r = self.client.post("/admin/details/", data)
        self.assertRedirects(r, "/admin/details/")
        html = self.client.get("/").content.decode()
        self.assertIn("0161 496 0000", html)
        self.assertIn("https://wa.me/447700900999", html)
        self.assertIn("9am to 6pm", html)
        self.assertIn("<th scope=\"row\">Sunday</th><td>Closed</td>", html)
        self.assertIn("in Manchester", html)
        self.assertIn('"openingHoursSpecification"', html)

    def test_requests_list_status_and_whatsapp_reply(self):
        svc = Service.objects.first()
        req = BookingRequest.objects.create(name="Grace Owusu", phone="07700 900456", service=svc, who="child",
                                            child_age=7, date=future(), time_of_day="afternoon")
        BusinessDetails.objects.filter(pk=1).update(country_code="44")
        self.login()
        html = self.client.get("/admin/requests/").content.decode()
        self.assertIn("Grace Owusu", html)
        self.assertIn("Their child, age 7", html)
        self.assertIn("https://wa.me/447700900456?text=Hi%20Grace", html)
        self.client.post(f"/admin/requests/{req.pk}/status/", {"status": "confirmed"})
        req.refresh_from_db()
        self.assertEqual(req.status, "confirmed")

    def test_faq_and_reviews(self):
        self.login()
        self.assertNotContains(self.client.get("/"), 'id="reviews"')  # hidden with no reviews
        self.client.post("/admin/reviews/new/", {"text": "Lovely braids!", "first_name": "Joy", "is_visible": "on"})
        self.assertContains(self.client.get("/"), "Lovely braids!")
        rv = Review.objects.get()
        self.client.post(f"/admin/reviews/{rv.pk}/toggle/")
        self.assertNotContains(self.client.get("/"), 'id="reviews"')
        faq = FAQ.objects.first()
        self.client.post(f"/admin/faqs/{faq.pk}/toggle/")
        self.assertNotContains(self.client.get("/"), faq.question)

    def test_password_reset_email(self):
        with self.settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            r = self.client.post("/admin/password-reset/", {"email": "owner@example.test"})
            self.assertRedirects(r, "/admin/password-reset/sent/")
            self.assertEqual(len(mail.outbox), 1)
            self.assertIn("/admin/password-reset/", mail.outbox[0].body)


class PageTests(TestCase):
    def test_seo_and_sharing(self):
        html = self.client.get("/").content.decode()
        title = re.search(r"<title>([^<]*)</title>", html).group(1)
        self.assertNotIn("[", title)  # placeholders never reach search results
        self.assertIn("Hair Braiding", title)
        self.assertIn('name="description"', html)
        for tag in ['property="og:image"', 'name="twitter:card"', '"@type": "HairSalon"', 'rel="icon"']:
            self.assertIn(tag, html)
        self.assertEqual(self.client.get("/sitemap.xml").status_code, 200)
        self.assertTrue((STATIC / "img" / "og-image.jpg").exists())

    def test_seeded_placeholders(self):
        html = self.client.get("/").content.decode()
        self.assertEqual(Service.objects.count(), 5)
        for p in ["[PRICE]", "[TIME]", "[PHONE]", "[ADDRESS]", "[HOURS]", "[OWNER NAME]"]:
            self.assertIn(p, html)

    @override_settings(CANONICAL_HOST="bellashairbraiding.com", ALLOWED_HOSTS=["bellashairbraiding.com", "www.bellashairbraiding.com"])
    def test_www_redirects(self):
        r = self.client.get("/?x=1", HTTP_HOST="www.bellashairbraiding.com")
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r["Location"].endswith("bellashairbraiding.com/?x=1"))
        self.assertNotIn("www.", r["Location"])

    def test_only_brand_colours_in_css(self):
        allowed = {"#fbf7f3", "#f2c4c0", "#e8d5c0", "#c4663f", "#3a2a24", "#ffffff", "#fff"}
        for css in (STATIC / "css").glob("*.css"):
            text = css.read_text()
            found = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{3,6}\b", re.sub(r"url\([^)]*\)", "", text))}
            self.assertTrue(found <= allowed, f"{css.name}: {found - allowed}")
            for rgba in re.findall(r"rgba?\(([^)]*)\)", text):
                # See-through versions of the brand colours only.
                rgb = ",".join(rgba.replace(" ", "").split(",")[:3])
                self.assertIn(rgb, {"58,42,36", "255,255,255", "251,247,243", "242,196,192", "232,213,192",
                                    "196,102,63"}, f"{css.name}: rgba({rgba})")

    def test_terracotta_text_only_large(self):
        # Every rule that sets color: terracotta must be a heading style of 24px or more.
        css = (STATIC / "css" / "site.css").read_text() + (STATIC / "css" / "admin.css").read_text()
        selectors = re.findall(r"([^{}]+)\{[^}]*(?<!-)color:\s*var\(--terracotta\)", css)
        allowed = {".section-head h2 em", ".hero h1", ".swoosh", ".form-card h3", ".thanks h3", ".auth h1"}
        for sel in selectors:
            self.assertIn(sel.strip().split("\n")[-1].strip(), allowed)


class DeployTests(TestCase):
    def test_client_ip_end_of_forwarded_header(self):
        from django.test import RequestFactory

        from .views import client_ip
        req = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="203.0.113.7, 10.0.0.2", REMOTE_ADDR="10.0.0.9")
        with override_settings(TRUST_X_FORWARDED_FOR=True, X_FORWARDED_FOR_CLIENT="first"):
            self.assertEqual(client_ip(req), "203.0.113.7")
        with override_settings(TRUST_X_FORWARDED_FOR=True, X_FORWARDED_FOR_CLIENT="last"):
            self.assertEqual(client_ip(req), "10.0.0.2")
        with override_settings(TRUST_X_FORWARDED_FOR=False):
            self.assertEqual(client_ip(req), "10.0.0.9")

    def test_ensure_admin_creates_once_and_never_resets(self):
        import os
        from unittest import mock

        from django.core.management import call_command
        User = get_user_model()
        env = {"ADMIN_EMAIL": "Owner@Example.test", "ADMIN_PASSWORD": "a-long-test-passphrase"}
        with mock.patch.dict(os.environ, env):
            call_command("ensure_admin", stdout=open(os.devnull, "w"))
        user = User.objects.get(username="owner@example.test")
        self.assertTrue(user.is_staff)
        user.set_password("changed-by-the-owner-1")
        user.save()
        with mock.patch.dict(os.environ, {**env, "ADMIN_PASSWORD": "something-else-entirely"}):
            call_command("ensure_admin", stdout=open(os.devnull, "w"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("changed-by-the-owner-1"))
        with mock.patch.dict(os.environ, {"ADMIN_EMAIL": "two@example.test", "ADMIN_PASSWORD": "short"}):
            call_command("ensure_admin", stdout=open(os.devnull, "w"), stderr=open(os.devnull, "w"))
        self.assertFalse(User.objects.filter(username="two@example.test").exists())

    def test_requests_page_removes_expired_requests(self):
        old = BookingRequest.objects.create(name="Old", phone="07700900333", phone_digits="07700900333",
                                            who="me", date=timezone.localdate(), time_of_day="morning")
        BookingRequest.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=400))
        staff = get_user_model().objects.create_user("o@example.test", "o@example.test", "pw-123456789", is_staff=True)
        self.client.force_login(staff)
        self.client.get(reverse("salon_admin:requests"))
        self.assertFalse(BookingRequest.objects.filter(pk=old.pk).exists())


def photo_file(name="braids.jpg", size=(1600, 1200), fmt="JPEG"):
    from io import BytesIO

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", size, (120, 80, 60)).save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


class RedesignTests(TestCase):
    def setUp(self):
        staff = get_user_model().objects.create_user("o@example.test", "o@example.test", "a-long-test-password",
                                                     is_staff=True)
        self.client.force_login(staff)

    def test_gallery_hidden_until_photos_exist(self):
        html = self.client.get("/").content.decode()
        self.assertNotIn('id="gallery"', html)
        self.assertNotIn("Photo coming soon", html)

    def test_upload_photo_shows_in_gallery_and_is_served(self):
        from .models import GalleryPhoto

        r = self.client.post("/admin/photos/new/", {"style": "knotless", "caption": "Waist-length knotless braids",
                                                    "is_visible": "on", "image": photo_file()})
        self.assertRedirects(r, "/admin/photos/")
        p = GalleryPhoto.objects.get()
        self.assertEqual((p.width, p.height), (960, 1200))  # cropped to portrait 4:5, never enlarged
        html = self.client.get("/").content.decode()
        self.assertIn('id="gallery"', html)
        self.assertIn('alt="Waist-length knotless braids"', html)
        img = self.client.get(p.large_url)
        self.assertEqual(img["Content-Type"], "image/webp")
        self.assertIn("immutable", img["Cache-Control"])
        self.assertEqual(self.client.get(p.url("s").replace(p.digest, "0" * 12)).status_code, 404)
        self.assertIn("<image:loc>", self.client.get("/sitemap.xml").content.decode())
        # Hidden photos disappear from the page and their URLs stop working.
        self.client.post(f"/admin/photos/{p.pk}/toggle/")
        self.assertEqual(self.client.get(p.large_url).status_code, 404)
        self.assertNotIn('id="gallery"', self.client.get("/").content.decode())

    def test_upload_rejects_non_images(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from .models import GalleryPhoto

        bad = SimpleUploadedFile("notes.jpg", b"not an image", content_type="image/jpeg")
        r = self.client.post("/admin/photos/new/", {"style": "box", "caption": "x", "image": bad})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "open that file", status_code=400)
        self.assertFalse(GalleryPhoto.objects.exists())

    def test_service_style_photo(self):
        svc = Service.objects.get(name="Knotless braids")
        self.assertEqual(svc.photo, "knotless")  # set by the migration
        html = self.client.get("/").content.decode()
        self.assertIn("styles/knotless-400", html)
        self.assertIn("Style inspiration", html)
        kids = Service.objects.get(name="Kids' styles")
        self.assertEqual(kids.photo, "")  # no adult photo on the kids' card
        r = self.client.post(f"/admin/services/{kids.pk}/", {"name": kids.name, "description": kids.description,
                                                             "price": "£40", "duration": "2 hours", "photo": "",
                                                             "is_visible": "on"})
        self.assertEqual(r.status_code, 302)

    def test_structured_data_skips_placeholders_and_lists_prices(self):
        import json

        def data():
            html = self.client.get("/").content.decode()
            return json.loads(re.search(r'application/ld\+json">(.*?)</script>', html, re.S).group(1))

        salon = next(g for g in data()["@graph"] if g["@type"] == "HairSalon")
        self.assertNotRegex(json.dumps(salon), r"\[[A-Z ]+\]")  # no [CITY], [PRICE] and so on
        self.assertNotIn("priceRange", salon)

        biz = BusinessDetails.load()
        biz.city, biz.address = "Leeds", "12 High Street"
        biz.save()
        Service.objects.filter(name="Cornrows").update(price="£45")
        Service.objects.filter(name="Box braids").update(price="£120")
        FAQ.objects.filter(question="Are kids welcome?").update(is_draft=False)
        graph = data()["@graph"]
        salon = next(g for g in graph if g["@type"] == "HairSalon")
        self.assertEqual(salon["priceRange"], "From £45")
        self.assertEqual(salon["address"]["addressLocality"], "Leeds")
        offers = {o["itemOffered"]["name"]: o for o in salon["hasOfferCatalog"]["itemListElement"]}
        self.assertEqual(offers["Cornrows"]["priceSpecification"]["priceCurrency"], "GBP")
        faq = next(g for g in graph if g["@type"] == "FAQPage")
        self.assertEqual([q["name"] for q in faq["mainEntity"]], ["Are kids welcome?"])
        html = self.client.get("/").content.decode()
        self.assertIn("<title>Bella's Hair Braiding in Leeds", html)
        self.assertIn("Styles from £45", html)
