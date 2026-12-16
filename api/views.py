import math
import re
import secrets
from datetime import datetime

from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from events.models import Event, Participant

from .utils import event_json, invalid, read_json, token_required

PER_PAGE = 5
PASSWORD_SPECIALS = "_#!%"


@csrf_exempt
@require_POST
def registr(request):
    data = read_json(request)
    email = str(data.get("email") or "").strip()
    password = str(data.get("password") or "")
    errors = {}
    if not email:
        errors["email"] = ["The email field is required."]
    else:
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = ["The email must be a valid email address."]
        else:
            if Participant.objects.filter(email__iexact=email).exists():
                errors["email"] = ["The email has already been taken."]
    if not password:
        errors["password"] = ["The password field is required."]
    else:
        problems = []
        if len(password) < 3:
            problems.append("The password must be at least 3 characters.")
        if not re.search(r"[A-Z]", password):
            problems.append("The password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", password):
            problems.append("The password must contain at least one lowercase letter.")
        if not re.search(r"\d", password):
            problems.append("The password must contain at least one digit.")
        if not any(ch in PASSWORD_SPECIALS for ch in password):
            problems.append("The password must contain one of the symbols: _ # ! %.")
        if problems:
            errors["password"] = problems
    if errors:
        return invalid(errors)
    Participant.objects.create(email=email, name=str(data.get("name") or "").strip(), password=make_password(password))
    return JsonResponse({"success": True}, status=201)


@csrf_exempt
@require_POST
def auth(request):
    data = read_json(request)
    email = str(data.get("email") or "").strip()
    password = str(data.get("password") or "")
    errors = {}
    if not email:
        errors["email"] = ["The email field is required."]
    if not password:
        errors["password"] = ["The password field is required."]
    if errors:
        return invalid(errors)
    participant = Participant.objects.filter(email__iexact=email).first()
    if participant is None or not check_password(password, participant.password):
        return invalid({"email": ["Invalid data"]}, message="Invalid data")
    participant.token = secrets.token_hex(32)
    participant.save(update_fields=["token"])
    return JsonResponse({"token": participant.token})


def parse_date(value):
    try:
        return datetime.strptime(value, "%d-%m-%Y").date()
    except (TypeError, ValueError):
        return None


@require_GET
@token_required
def event_list(request):
    events = Event.objects.all()
    name = request.GET.get("name", "").strip()
    if name:
        events = events.filter(name__icontains=name)
    date_from = parse_date(request.GET.get("date_from"))
    if date_from:
        events = events.filter(start_date__gte=date_from)
    date_to = parse_date(request.GET.get("date_to"))
    if date_to:
        events = events.filter(start_date__lte=date_to)
    total = events.count()
    pages = max(1, math.ceil(total / PER_PAGE))
    try:
        current = int(request.GET.get("page", 1))
    except ValueError:
        current = 1
    current = min(max(current, 1), pages)
    items = events[(current - 1) * PER_PAGE: current * PER_PAGE]
    return JsonResponse(
        {
            "data": [event_json(event, request) for event in items],
            "pagination": {"total": pages, "current": current, "per_page": PER_PAGE},
        }
    )


@require_GET
@token_required
def event_talks(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    return JsonResponse(
        {
            "data": [
                {
                    "id": talk.id,
                    "title": talk.title,
                    "speaker": talk.speaker,
                    "start_time": talk.start_time.strftime("%H:%M"),
                    "duration": talk.duration,
                }
                for talk in event.talks.all()
            ]
        }
    )
