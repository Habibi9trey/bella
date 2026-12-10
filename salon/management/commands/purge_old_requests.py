from django.conf import settings
from django.core.management.base import BaseCommand

from salon.models import BookingRequest, Throttle


class Command(BaseCommand):
    help = "Delete booking requests older than BOOKING_RETENTION_DAYS (365) and old rate-limit records. Run daily."

    def handle(self, **opts):
        n = BookingRequest.purge_old(settings.BOOKING_RETENTION_DAYS)
        Throttle.purge()
        self.stdout.write(f"Deleted {n} booking request(s) older than {settings.BOOKING_RETENTION_DAYS} days.")
