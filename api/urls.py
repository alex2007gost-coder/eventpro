from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("registr", views.registr, name="registr"),
    path("auth", views.auth, name="auth"),
    path("events", views.event_list, name="events"),
    path("events/<int:event_id>", views.event_talks, name="event_talks"),
]
