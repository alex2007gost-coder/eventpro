import base64
from io import BytesIO

import barcode
from barcode.writer import ImageWriter
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import EventForm, LoginForm, TalkForm
from .models import Event, Order, Talk
from .services import make_thumbnail

panel_required = staff_member_required(login_url="panel:login")

MAX_TALKS = 10


def login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("panel:events")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.user)
        return redirect("panel:events")
    return render(request, "panel/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("panel:login")


@panel_required
def event_list(request):
    page = Paginator(Event.objects.all(), 5).get_page(request.GET.get("page"))
    return render(request, "panel/event_list.html", {"page": page})


@panel_required
def event_create(request):
    form = EventForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        event.save()
        make_thumbnail(event)
        event.save()
        messages.success(request, "Мероприятие создано")
        return redirect("panel:events")
    return render(request, "panel/event_form.html", {"form": form, "title": "Новое мероприятие"})


@panel_required
def event_edit(request, pk):
    event = get_object_or_404(Event, pk=pk)
    form = EventForm(request.POST or None, request.FILES or None, instance=event)
    if request.method == "POST" and form.is_valid():
        new_cover = "img" in request.FILES
        event = form.save()
        if new_cover:
            make_thumbnail(event)
            event.save()
        messages.success(request, "Мероприятие сохранено")
        return redirect("panel:events")
    return render(request, "panel/event_form.html", {"form": form, "title": "Редактирование мероприятия", "event": event})


@panel_required
@require_POST
def event_delete(request, pk):
    event = get_object_or_404(Event, pk=pk)
    event.delete()
    messages.success(request, "Мероприятие удалено")
    return redirect("panel:events")


@panel_required
def talk_list(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    return render(
        request,
        "panel/talk_list.html",
        {"event": event, "talks": event.talks.all(), "can_add": event.talks.count() < MAX_TALKS, "can_delete": not event.has_paid_tickets()},
    )


@panel_required
def talk_create(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    if event.talks.count() >= MAX_TALKS:
        messages.error(request, "У мероприятия уже 10 докладов")
        return redirect("panel:talks", event_pk=event.pk)
    form = TalkForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        talk = form.save(commit=False)
        talk.event = event
        talk.save()
        messages.success(request, "Доклад добавлен")
        return redirect("panel:talks", event_pk=event.pk)
    return render(request, "panel/talk_form.html", {"form": form, "event": event, "title": "Новый доклад"})


@panel_required
def talk_edit(request, pk):
    talk = get_object_or_404(Talk, pk=pk)
    form = TalkForm(request.POST or None, instance=talk)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Доклад сохранён")
        return redirect("panel:talks", event_pk=talk.event_id)
    return render(request, "panel/talk_form.html", {"form": form, "event": talk.event, "title": "Редактирование доклада"})


@panel_required
@require_POST
def talk_delete(request, pk):
    talk = get_object_or_404(Talk, pk=pk)
    if talk.event.has_paid_tickets():
        messages.error(request, "Нельзя удалить доклад: на мероприятие уже проданы билеты")
    else:
        talk.delete()
        messages.success(request, "Доклад удалён")
    return redirect("panel:talks", event_pk=talk.event_id)


@panel_required
def participant_list(request):
    orders = Order.objects.select_related("participant", "event").exclude(status=Order.CANCELLED)
    event_id = request.GET.get("event")
    if event_id:
        orders = orders.filter(event_id=event_id)
    return render(
        request,
        "panel/participant_list.html",
        {"orders": orders, "events": Event.objects.all(), "current": event_id},
    )


@panel_required
def ticket_print(request, pk):
    order = get_object_or_404(Order.objects.select_related("participant", "event"), pk=pk, status=Order.PAID)
    buffer = BytesIO()
    barcode.get("code128", order.ticket_number, writer=ImageWriter()).write(
        buffer, {"module_width": 0.4, "module_height": 15, "quiet_zone": 2, "write_text": False}
    )
    image = base64.b64encode(buffer.getvalue()).decode()
    return render(request, "panel/ticket.html", {"order": order, "barcode": image})
