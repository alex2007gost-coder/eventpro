from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("registr", views.registr, name="registr"),
    path("auth", views.auth, name="auth"),
    path("events", views.event_list, name="events"),
    path("events/<int:event_id>", views.event_talks, name="event_talks"),
    path("events/<int:event_id>/buy", views.event_buy, name="event_buy"),
    path("payment-webhook", views.payment_webhook, name="payment_webhook"),
    path("pay/<str:payment_id>", views.pay_page, name="pay"),
    path("my-tickets", views.my_tickets, name="my_tickets"),
    path("orders/<int:order_id>", views.order_cancel, name="order_cancel"),
    path("check-ticket", views.ticket_check, name="check_ticket"),
]
