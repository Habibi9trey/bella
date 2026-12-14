import os

from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = ("Create the first admin from ADMIN_EMAIL and ADMIN_PASSWORD, for hosts without a shell. "
            "Does nothing if either is unset or that admin already exists, so it never resets a password.")

    def handle(self, **opts):
        email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
        password = os.environ.get("ADMIN_PASSWORD", "")
        if not email or not password:
            self.stdout.write("ensure_admin: ADMIN_EMAIL or ADMIN_PASSWORD not set; skipping.")
            return
        User = get_user_model()
        if User.objects.filter(username=email).exists():
            self.stdout.write(f"ensure_admin: {email} already exists; leaving it unchanged.")
            return
        user = User(username=email, email=email, is_staff=True, is_active=True)
        try:
            password_validation.validate_password(password, user)
        except ValidationError as e:
            # Don't fail the deploy: say clearly what to fix instead.
            self.stderr.write(self.style.WARNING(
                "ensure_admin: ADMIN_PASSWORD was not accepted (" + " ".join(e.messages)
                + "). No admin created. Change it in the host's settings and deploy again."))
            return
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(
            f"ensure_admin: created admin {email}. Remove ADMIN_PASSWORD from the host's settings now."))
