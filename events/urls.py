from django.urls import path

from . import views

app_name = "panel"

urlpatterns = [
    path("", views.event_list, name="events"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("events/create/", views.event_create, name="event_create"),
    path("events/<int:pk>/edit/", views.event_edit, name="event_edit"),
    path("events/<int:pk>/delete/", views.event_delete, name="event_delete"),
    path("events/<int:event_pk>/talks/", views.talk_list, name="talks"),
    path("events/<int:event_pk>/talks/create/", views.talk_create, name="talk_create"),
    path("talks/<int:pk>/edit/", views.talk_edit, name="talk_edit"),
    path("talks/<int:pk>/delete/", views.talk_delete, name="talk_delete"),
    path("participants/", views.participant_list, name="participants"),
    path("tickets/<int:pk>/", views.ticket_print, name="ticket"),
]
