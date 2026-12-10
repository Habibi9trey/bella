"""Starting content: the five services with placeholder prices, draft FAQ answers,
business details with placeholders, and opening hours (all open, times still [HOURS]).
Everything here can be changed in the admin area."""
from django.db import migrations

SERVICES = [
    ("Knotless braids", "Light, neat and gentle on your scalp, with a natural look at the root."),
    ("Box braids", "The classic. Neat square parts in the size and length you like."),
    ("Cornrows", "Clean lines close to the scalp, straight back or with a design."),
    ("Twists", "Soft two-strand twists that are easy to wear and easy to love."),
    ("Kids' styles", "Neat, gentle styles for little heads, with breaks when they need them."),
]

FAQS = [
    ("How long does a style take?",
     "It depends on the style, length and size. Each style above shows a rough time, and we'll give you a "
     "better idea when we confirm your booking."),
    ("Is hair included?",
     "[HAIR INCLUDED ANSWER]. Not sure what to bring? Ask in your booking notes and we'll tell you."),
    ("How should I prepare my hair?",
     "Come with clean, dry hair that's been washed and detangled. Skip heavy oils and products on the day. "
     "Bring a snack and something to watch."),
    ("Are kids welcome?",
     "Yes! When you book, choose \"My child\" and tell us their age so we can plan the right style and breaks."),
    ("How do I pay?", "You pay at the salon on the day. We take [PAYMENT METHODS]."),
]


def seed(apps, schema_editor):
    Service = apps.get_model("salon", "Service")
    FAQ = apps.get_model("salon", "FAQ")
    BusinessDetails = apps.get_model("salon", "BusinessDetails")
    OpeningHours = apps.get_model("salon", "OpeningHours")
    if not Service.objects.exists():
        for i, (name, desc) in enumerate(SERVICES):
            Service.objects.create(name=name, description=desc, price="[PRICE]", duration="[TIME]",
                                   position=i, is_draft=True)
    if not FAQ.objects.exists():
        for i, (q, a) in enumerate(FAQS):
            FAQ.objects.create(question=q, answer=a, position=i, is_draft=True)
    BusinessDetails.objects.get_or_create(pk=1)
    for day in range(7):
        OpeningHours.objects.get_or_create(day=day, defaults={"is_open": True})


class Migration(migrations.Migration):
    dependencies = [("salon", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
