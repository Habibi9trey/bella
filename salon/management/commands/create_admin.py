import getpass

from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create (or reset the password of) an admin user who signs in with their email."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--password", help="Skip the prompt (avoid on shared machines: it stays in shell history).")

    def handle(self, email, password=None, **opts):
        User = get_user_model()
        email = email.strip().lower()
        if "@" not in email:
            raise CommandError("Please give an email address.")
        user = User.objects.filter(username=email).first() or User(username=email, email=email)
        if password is None:
            password = getpass.getpass("Password: ")
            if password != getpass.getpass("Password again: "):
                raise CommandError("The passwords don't match.")
        try:
            password_validation.validate_password(password, user)
        except ValidationError as e:
            raise CommandError(" ".join(e.messages))
        created = user.pk is None
        user.email = email
        user.is_staff = True
        user.is_active = True
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} admin {email}. Sign in at /admin/"))
