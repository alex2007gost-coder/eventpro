import math
import re
import secrets
from datetime import datetime

from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from events.models import Event, Order, Participant
from events.services import check_ticket, create_payment, make_ticket_number

from .utils import event_json, forbidden, invalid, read_json, token_required

PER_PAGE = 5
PASSWORD_SPECIALS = "_#!%"
CARD_SUCCESS = "8888000000001111"
CARD_FAILED = "8888000000002222"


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


@csrf_exempt
@require_POST
@token_required
def event_buy(request, event_id):
    with transaction.atomic():
        event = get_object_or_404(Event.objects.select_for_update(), pk=event_id)
        today = timezone.localdate()
        if event.start_date <= today:
            return invalid({"event": ["The event has already started or finished."]})
        if event.sold_count() >= event.capacity:
            return invalid({"event": ["There are no free seats."]})
        order = Order(participant=request.participant, event=event)
        order.payment_id, pay_url = create_payment(order, request)
        order.save()
    return JsonResponse({"pay_url": pay_url})


def apply_payment(payment_id, status):
    order = Order.objects.select_related("event", "participant").filter(payment_id=payment_id).first()
    if order is None or order.status not in (Order.PENDING, Order.FAILED):
        return order
    if status == "success":
        order.status = Order.PAID
        order.ticket_number = make_ticket_number(order)
    else:
        order.status = Order.FAILED
    order.save()
    return order


@csrf_exempt
@require_POST
def payment_webhook(request):
    data = read_json(request)
    status = data.get("status")
    if data.get("order_id") and status in ("success", "failed"):
        apply_payment(str(data["order_id"]), status)
    return HttpResponse(status=204)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def pay_page(request, payment_id):
    order = get_object_or_404(Order.objects.select_related("event"), payment_id=payment_id)
    context = {"order": order}
    if request.method == "POST" and order.status in (Order.PENDING, Order.FAILED):
        card = re.sub(r"\D", "", request.POST.get("card", ""))
        if card == CARD_SUCCESS:
            order = apply_payment(payment_id, "success")
        elif card == CARD_FAILED:
            order = apply_payment(payment_id, "failed")
        else:
            context["error"] = "Неверный номер карты"
        context["order"] = order
    return render(request, "api/pay.html", context)


@require_GET
@token_required
def my_tickets(request):
    orders = request.participant.orders.select_related("event").exclude(status=Order.CANCELLED)
    return JsonResponse({"data": [event_json(order.event, request, item_id=order.id) for order in orders]})


@require_GET
@token_required
def order_cancel(request, order_id):
    order = request.participant.orders.filter(pk=order_id).first()
    if order is None:
        return forbidden()
    if order.status not in (Order.PENDING, Order.FAILED):
        return JsonResponse({"status": "was payed"}, status=418)
    order.status = Order.CANCELLED
    order.save(update_fields=["status"])
    return JsonResponse({"status": "success"})


@csrf_exempt
@require_POST
def ticket_check(request):
    data = read_json(request)
    number = str(data.get("ticket_number") or "").strip()
    if not number:
        return invalid({"ticket_number": ["The ticket number field is required."]})
    exists = Order.objects.filter(ticket_number=number, status=Order.PAID).exists()
    valid = exists and check_ticket(number)
    return JsonResponse({"status": "success" if valid else "failed"})
