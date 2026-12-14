from datetime import timedelta

from django import forms
from django.conf import settings
from django.utils import timezone

from .models import (
    FAQ, GALLERY_STYLES, BookingRequest, BusinessDetails, GalleryPhoto, OpeningHours, Review, Service, Throttle,
    digits,
)
from .photos import PhotoError, process

DAY_NAMES = dict(OpeningHours.DAYS)


class BookingForm(forms.Form):
    """The public booking request. Every rule here is also mirrored in site.js so
    people see errors as they type, but this is the one that counts."""

    name = forms.CharField(max_length=80, error_messages={"required": "Please tell us your name."})
    phone = forms.CharField(max_length=30, error_messages={"required": "Please enter a phone number we can reach you on."})
    service = forms.ModelChoiceField(
        queryset=Service.objects.none(), empty_label="Choose a style",
        error_messages={"required": "Please choose a style.", "invalid_choice": "Please choose a style from the list."},
    )
    who = forms.ChoiceField(
        choices=BookingRequest.Who.choices, widget=forms.RadioSelect,
        error_messages={"required": "Please choose who the appointment is for."},
    )
    child_age = forms.IntegerField(required=False, min_value=0, max_value=17,
                                   error_messages={"invalid": "Please enter your child's age as a number.",
                                                   "min_value": "Please enter your child's age as a number.",
                                                   "max_value": "For ages 18 and over, choose \"Me\"."})
    date = forms.DateField(error_messages={"required": "Please pick a date.", "invalid": "Please pick a date."})
    time_of_day = forms.ChoiceField(
        choices=BookingRequest.TimeOfDay.choices, widget=forms.RadioSelect,
        error_messages={"required": "Please choose a time of day."},
    )
    notes = forms.CharField(required=False, max_length=500, widget=forms.Textarea)
    website = forms.CharField(required=False)  # honeypot: people never see or fill this

    def __init__(self, *args, ip=None, **kwargs):
        self.ip = ip
        super().__init__(*args, **kwargs)
        self.fields["service"].queryset = Service.objects.filter(is_visible=True)

    @staticmethod
    def earliest_date():
        return timezone.localdate() + timedelta(days=1)

    @staticmethod
    def latest_date():
        return timezone.localdate() + timedelta(days=180)

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if len(name) < 2:
            raise forms.ValidationError("Please tell us your name.")
        return name

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        d = digits(phone)
        if not 7 <= len(d) <= 15:
            raise forms.ValidationError("Please enter a phone number we can reach you on.")
        return phone

    def clean_date(self):
        d = self.cleaned_data["date"]
        if d < self.earliest_date():
            raise forms.ValidationError("Please pick a date from tomorrow onwards.")
        if d > self.latest_date():
            raise forms.ValidationError("Please pick a date in the next 6 months.")
        if d.weekday() not in OpeningHours.open_weekdays():
            raise forms.ValidationError(f"We're closed on {DAY_NAMES[d.weekday()]}s. Please pick another day.")
        return d

    def clean(self):
        data = super().clean()
        if data.get("who") == BookingRequest.Who.CHILD and data.get("child_age") is None and "child_age" not in self.errors:
            self.add_error("child_age", "Please tell us how old your child is.")
        if data.get("who") == BookingRequest.Who.ME:
            data["child_age"] = None
        if self.data.get("website"):
            raise forms.ValidationError("spam", code="spam")
        phone = data.get("phone")
        if phone:
            since = timezone.now() - timedelta(hours=24)
            # Compare the last 9 digits so "+44 7700 900123" and "07700 900123" count as one number.
            tail = digits(phone)[-9:]
            recent = BookingRequest.objects.filter(phone_digits__endswith=tail, created_at__gte=since).count()
            if recent >= settings.BOOKING_LIMIT_PER_PHONE:
                raise forms.ValidationError(
                    "We've already had a few requests from this number today. "
                    "We'll be in touch soon, or message us on WhatsApp.", code="limit")
        if self.ip and Throttle.count(f"book:{self.ip}", 60) >= settings.BOOKING_LIMIT_PER_IP:
            raise forms.ValidationError(
                "Too many requests from this connection. Please try again later or message us on WhatsApp.",
                code="limit")
        return data

    def save(self):
        d = self.cleaned_data
        return BookingRequest.objects.create(
            name=d["name"], phone=d["phone"], service=d["service"], service_name=d["service"].name,
            who=d["who"], child_age=d.get("child_age"), date=d["date"], time_of_day=d["time_of_day"],
            notes=d.get("notes", "").strip(),
        )


# ---------- Admin forms ----------

class EmailLoginForm(forms.Form):
    email = forms.EmailField(error_messages={"required": "Please enter your email.", "invalid": "Please enter a valid email."})
    password = forms.CharField(widget=forms.PasswordInput, strip=False,
                               error_messages={"required": "Please enter your password."})


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ["name", "description", "price", "duration", "photo", "is_visible"]
        error_messages = {
            "name": {"required": "Please enter a name."},
            "description": {"required": "Please add a short description."},
            "price": {"required": 'Please enter a "from" price, like £120.'},
            "duration": {"required": "Please enter a rough time, like 4 to 6 hours."},
        }


class FAQForm(forms.ModelForm):
    class Meta:
        model = FAQ
        fields = ["question", "answer", "is_visible"]
        widgets = {"answer": forms.Textarea(attrs={"rows": 4})}
        error_messages = {"question": {"required": "Please enter the question."},
                          "answer": {"required": "Please enter the answer."}}


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["text", "first_name", "is_visible"]
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}
        error_messages = {"text": {"required": "Please enter what the client said."},
                          "first_name": {"required": "Please enter the client's first name."}}


class BusinessForm(forms.ModelForm):
    class Meta:
        model = BusinessDetails
        fields = ["phone", "whatsapp", "country_code", "email", "reply_time",
                  "address", "city", "postcode", "parking",
                  "owner_name", "about", "about_is_draft",
                  "instagram", "tiktok", "facebook", "google_business_url"]
        widgets = {"parking": forms.Textarea(attrs={"rows": 2}), "about": forms.Textarea(attrs={"rows": 4})}

    def clean_country_code(self):
        return digits(self.cleaned_data["country_code"])


class HoursForm(forms.ModelForm):
    class Meta:
        model = OpeningHours
        fields = ["is_open", "opens", "closes"]
        widgets = {"opens": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
                   "closes": forms.TimeInput(attrs={"type": "time"}, format="%H:%M")}


HoursFormSet = forms.modelformset_factory(OpeningHours, form=HoursForm, extra=0)


class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=BookingRequest.Status.choices)



class GalleryPhotoForm(forms.ModelForm):
    """Upload a new photo, or change the style and caption of one already there."""

    image = forms.FileField(
        label="Photo", required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        help_text="A clear photo of the finished style. We crop it to portrait and make it small enough to load fast.",
    )

    class Meta:
        model = GalleryPhoto
        fields = ["style", "caption", "is_visible"]
        error_messages = {
            "style": {"required": "Please choose a style."},
            "caption": {"required": "Please describe the photo in a few words."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["style"].choices = [("", "Choose a style")] + list(GALLERY_STYLES)
        self.processed = None

    def clean_image(self):
        upload = self.cleaned_data.get("image")
        if not upload:
            if not self.instance.pk:
                raise forms.ValidationError("Please choose a photo.")
            return None
        if GalleryPhoto.objects.count() >= GalleryPhoto.LIMIT and not self.instance.pk:
            raise forms.ValidationError(
                f"The gallery holds up to {GalleryPhoto.LIMIT} photos. Delete an older one first.")
        try:
            self.processed = process(upload)
        except PhotoError as e:
            raise forms.ValidationError(str(e))
        return upload

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.processed:
            p = self.processed
            obj.large, obj.small = p["large"], p["small"]
            obj.width, obj.height, obj.digest = p["width"], p["height"], p["digest"]
        if commit:
            obj.save()
        return obj
