import json
import random
import string
import uuid
from io import BytesIO
from pathlib import Path
from urllib import request as urlrequest

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image


def make_thumbnail(event):
    event.img.open("rb")
    image = Image.open(event.img)
    image.load()
    event.img.close()
    image.thumbnail((300, 300))
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    original = Path(event.img.name)
    name = f"mpic_{original.stem.split('/')[-1]}{original.suffix.lower()}"
    if event.thumb:
        event.thumb.delete(save=False)
    event.thumb.save(name, ContentFile(buffer.getvalue()), save=False)


def call_service(path, payload):
    url = settings.SERVICE_HOST.rstrip("/") + path
    req = urlrequest.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "ClientId": settings.CLIENT_ID,
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode() or "{}")


def service_ticket_code(order):
    if settings.SERVICE_HOST:
        data = call_service("/create-ticket", {"user_id": order.participant_id, "event_id": order.event_id})
        code = data.get("ticket_code") or data.get(" ticket_code ") or ""
        return str(code).strip()[:6]
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def make_ticket_number(order):
    code = service_ticket_code(order)
    digits = "".join(random.choices(string.digits, k=5)) + "1"
    return f"{code}{digits}"


def check_ticket(ticket_number):
    if settings.SERVICE_HOST:
        data = call_service("/check-ticket", {"ticket_number": ticket_number})
        return data.get("status") == "success"
    return str(ticket_number).endswith("1")


def create_payment(order, request):
    payment_id = uuid.uuid4().hex
    pay_url = request.build_absolute_uri(f"/event-api/pay/{payment_id}")
    return payment_id, pay_url
