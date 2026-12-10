from .models import BusinessDetails


def site(request):
    """Business details on every page (header, footer, WhatsApp button)."""
    return {"biz": BusinessDetails.load()}
