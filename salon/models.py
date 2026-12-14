import hashlib
import hmac
import re
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


def digits(value):
    return re.sub(r"\D", "", value or "")


def is_placeholder(value):
    """True while a value is still a starter placeholder like [CITY] or empty."""
    return not value or "[" in value


class Orderable(models.Model):
    position = models.PositiveIntegerField(default=0, db_index=True)
    is_visible = models.BooleanField("Show on site", default=True)

    class Meta:
        abstract = True
        ordering = ["position", "id"]

    def move(self, direction):
        """Swap places with the neighbour above (-1) or below (+1)."""
        rows = list(type(self).objects.order_by("position", "id").values_list("pk", "position"))
        ids = [pk for pk, _ in rows]
        i = ids.index(self.pk)
        j = i + direction
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
            current = dict(rows)
            for n, pk in enumerate(ids):
                if current[pk] != n:
                    type(self).objects.filter(pk=pk).update(position=n)

    def save(self, *args, **kwargs):
        if self._state.adding and not self.position:
            last = type(self).objects.aggregate(m=models.Max("position"))["m"]
            self.position = 0 if last is None else last + 1
        super().save(*args, **kwargs)


# Illustrative "style inspiration" photos bundled with the site (static/salon/img/styles/).
# They show what a style looks like, not Bella's own work, and are labelled that way on the page.
STYLE_PHOTOS = [
    ("", "No photo"),
    ("knotless", "Long knotless braids"),
    ("boho", "Boho braids with curls"),
    ("cornrows", "Cornrows"),
    ("twists", "Senegalese twists"),
    ("bob", "Braided bob"),
    ("fulani", "Fulani braids"),
]


class Service(Orderable):
    name = models.CharField(max_length=60)
    description = models.CharField("One-line description", max_length=140)
    price = models.CharField('"From" price', max_length=30, help_text="Include the currency sign, for example £120")
    duration = models.CharField("Rough time", max_length=40, help_text="For example 4 to 6 hours")
    photo = models.CharField("Style inspiration photo", max_length=20, choices=STYLE_PHOTOS, blank=True, default="",
                             help_text="An example photo of the style. It's labelled \"Style inspiration\" on the site.")
    is_draft = models.BooleanField("Wording still a draft", default=False)

    class Meta(Orderable.Meta):
        pass

    def __str__(self):
        return self.name

    @property
    def photo_alt(self):
        return f"Style inspiration: {dict(STYLE_PHOTOS).get(self.photo, '').lower()}" if self.photo else ""

    @property
    def price_number(self):
        """The price as a number for search engines, or None while it's a placeholder like [PRICE]."""
        m = re.search(r"\d+(?:[.,]\d{1,2})?", self.price or "")
        return m.group(0).replace(",", ".") if m and not is_placeholder(self.price) else None


GALLERY_STYLES = [
    ("knotless", "Knotless"), ("box", "Box braids"), ("cornrows", "Cornrows"),
    ("twists", "Twists"), ("kids", "Kids"), ("other", "Other"),
]


class GalleryPhoto(Orderable):
    """A real client photo uploaded in the admin area. The resized images are stored in the
    database, because hosts like Render's free plan don't keep uploaded files between deploys."""
    style = models.CharField(max_length=20, choices=GALLERY_STYLES)
    caption = models.CharField("Describe the photo", max_length=140,
                               help_text="For people who can't see it, for example: Waist-length knotless braids with gold cuffs")
    large = models.BinaryField(editable=False)
    small = models.BinaryField(editable=False)
    width = models.PositiveIntegerField(editable=False)
    height = models.PositiveIntegerField(editable=False)
    digest = models.CharField(max_length=16, editable=False)  # changes the URL when the image changes
    uploaded_at = models.DateTimeField(auto_now_add=True)

    LIMIT = 60  # keeps the free database small

    class Meta(Orderable.Meta):
        verbose_name = "photo"

    def __str__(self):
        return self.caption

    def url(self, size):
        from django.urls import reverse
        return reverse("photo", args=[self.pk, self.digest, size])

    @property
    def small_url(self):
        return self.url("s")

    @property
    def large_url(self):
        return self.url("l")


class FAQ(Orderable):
    question = models.CharField(max_length=140)
    answer = models.TextField(max_length=1000)
    is_draft = models.BooleanField("Wording still a draft", default=False)

    class Meta(Orderable.Meta):
        verbose_name = "question"

    def __str__(self):
        return self.question


class Review(Orderable):
    text = models.TextField("What the client said", max_length=600)
    first_name = models.CharField("Client's first name", max_length=40)

    class Meta(Orderable.Meta):
        pass

    def __str__(self):
        return f"{self.first_name}: {self.text[:40]}"


class BusinessDetails(models.Model):
    """One row only. Everything here is editable in the admin area."""

    phone = models.CharField("Phone number", max_length=30, default="[PHONE]")
    whatsapp = models.CharField(
        "WhatsApp number", max_length=30, default="[PHONE]",
        help_text="With country code, for example 44 7700 900123",
    )
    country_code = models.CharField(
        "Country calling code", max_length=4, blank=True,
        help_text="Digits only, for example 44 or 1. Used to turn clients' local numbers into WhatsApp links.",
    )
    email = models.EmailField("Email for booking requests", default="hello@bellashairbraiding.com")
    reply_time = models.CharField(
        "How quickly you reply", max_length=40, default="[REPLY TIME]",
        help_text='Shown on the thank-you screen, for example "2 hours"',
    )
    address = models.CharField("Street address", max_length=200, default="[ADDRESS]")
    city = models.CharField(max_length=80, default="[CITY]")
    postcode = models.CharField("Postcode or ZIP", max_length=20, blank=True)
    parking = models.TextField("Parking and transport", max_length=400, default="[PARKING AND TRANSPORT]")
    owner_name = models.CharField("Your name", max_length=60, default="[OWNER NAME]")
    about = models.TextField(
        "About you", max_length=800,
        default=(
            "I opened Bella's so everyday women, girls and families have a warm, easy place to get "
            "their hair done. No fuss and no scary prices. Just neat braids, good chats and a comfy chair."
        ),
    )
    about_is_draft = models.BooleanField("About text still a draft", default=True)
    instagram = models.URLField(blank=True, default="https://instagram.com/bellashairbraiding")
    tiktok = models.URLField("TikTok", blank=True, default="https://tiktok.com/@bellashairbraiding")
    facebook = models.URLField(blank=True, default="https://facebook.com/bellashairbraiding")
    google_business_url = models.URLField("Google Business Profile link", blank=True)

    class Meta:
        verbose_name_plural = "business details"

    def __str__(self):
        return "Business details"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def city_ready(self):
        return not is_placeholder(self.city)

    @property
    def whatsapp_digits(self):
        return digits(self.whatsapp) or "[PHONE]"

    @property
    def phone_digits(self):
        return digits(self.phone)

    def client_whatsapp_digits(self, number):
        """Best guess at an international number for a client's phone."""
        raw = (number or "").strip()
        d = digits(raw)
        if raw.startswith("+"):
            return d
        if d.startswith("00"):
            return d[2:]
        if d.startswith("0") and self.country_code:
            return digits(self.country_code) + d[1:]
        return d


class OpeningHours(models.Model):
    DAYS = [(0, "Monday"), (1, "Tuesday"), (2, "Wednesday"), (3, "Thursday"),
            (4, "Friday"), (5, "Saturday"), (6, "Sunday")]
    day = models.PositiveSmallIntegerField(choices=DAYS, unique=True)
    is_open = models.BooleanField("Open", default=True)
    opens = models.TimeField(null=True, blank=True)
    closes = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ["day"]
        verbose_name_plural = "opening hours"

    def __str__(self):
        return self.get_day_display()

    def clean(self):
        if self.is_open and self.opens and self.closes and self.closes <= self.opens:
            raise ValidationError("Closing time must be after opening time.")

    @property
    def label(self):
        if not self.is_open:
            return "Closed"
        if not (self.opens and self.closes):
            return "[HOURS]"
        fmt = lambda t: t.strftime("%-I:%M%p").lower().replace(":00", "")
        return f"{fmt(self.opens)} to {fmt(self.closes)}"

    @classmethod
    def open_weekdays(cls):
        rows = list(cls.objects.all())
        if not rows:
            return set(range(7))
        return {r.day for r in rows if r.is_open}


class BookingRequest(models.Model):
    class Who(models.TextChoices):
        ME = "me", "Me"
        CHILD = "child", "My child"

    class TimeOfDay(models.TextChoices):
        MORNING = "morning", "Morning"
        AFTERNOON = "afternoon", "Afternoon"
        EVENING = "evening", "Evening"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONFIRMED = "confirmed", "Confirmed"
        DECLINED = "declined", "Declined"
        DONE = "done", "Done"

    name = models.CharField(max_length=80)
    phone = models.CharField(max_length=30)
    phone_digits = models.CharField(max_length=20, db_index=True, editable=False)
    service = models.ForeignKey(Service, null=True, on_delete=models.SET_NULL, related_name="requests")
    service_name = models.CharField(max_length=60)  # kept if the service is later renamed or deleted
    who = models.CharField(max_length=10, choices=Who.choices)
    child_age = models.PositiveSmallIntegerField(null=True, blank=True)
    date = models.DateField("Preferred date")
    time_of_day = models.CharField("Preferred time", max_length=10, choices=TimeOfDay.choices)
    notes = models.TextField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}, {self.service_name}, {self.date}"

    def save(self, *args, **kwargs):
        self.phone_digits = digits(self.phone)
        if self.service and not self.service_name:
            self.service_name = self.service.name
        super().save(*args, **kwargs)

    @property
    def first_name(self):
        return (self.name.split() or [""])[0]

    @property
    def who_label(self):
        if self.who == self.Who.CHILD:
            return f"Their child, age {self.child_age}" if self.child_age is not None else "Their child"
        return "The client"

    @classmethod
    def purge_old(cls, days):
        cutoff = timezone.now() - timedelta(days=days)
        return cls.objects.filter(created_at__lt=cutoff).delete()[0]


class Throttle(models.Model):
    """Timestamps of attempts, for simple rate limits that work across server processes.
    Keys are hashed so no raw IP addresses or emails are stored."""

    key = models.CharField(max_length=64, db_index=True)
    at = models.DateTimeField(default=timezone.now, db_index=True)

    @staticmethod
    def _k(key):
        from django.conf import settings
        return hmac.new(settings.SECRET_KEY.encode(), key.encode(), hashlib.sha256).hexdigest()

    @classmethod
    def hit(cls, key):
        cls.objects.create(key=cls._k(key))

    @classmethod
    def count(cls, key, minutes):
        since = timezone.now() - timedelta(minutes=minutes)
        return cls.objects.filter(key=cls._k(key), at__gte=since).count()

    @classmethod
    def clear(cls, key):
        cls.objects.filter(key=cls._k(key)).delete()

    @classmethod
    def purge(cls, older_than_minutes=60 * 24):
        cls.objects.filter(at__lt=timezone.now() - timedelta(minutes=older_than_minutes)).delete()
