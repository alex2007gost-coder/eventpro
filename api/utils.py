import json
from functools import wraps

from django.http import JsonResponse

from events.models import Participant


def read_json(request):
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def invalid(errors, message="Invalid fields"):
    return JsonResponse({"message": message, "errors": errors}, status=422)


def forbidden():
    return JsonResponse({"message": "Forbidden for you"}, status=403)


def token_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header[7:].strip() if header.startswith("Bearer ") else ""
        participant = Participant.objects.filter(token=token).first() if token else None
        if participant is None:
            return forbidden()
        request.participant = participant
        return view(request, *args, **kwargs)

    return wrapper


def event_json(event, request, item_id=None):
    return {
        "id": item_id if item_id is not None else event.id,
        "name": event.name,
        "description": event.description,
        "capacity": event.capacity,
        "img": request.build_absolute_uri(event.img.url) if event.img else None,
        "start_date": event.start_date.strftime("%d-%m-%Y"),
        "end_date": event.end_date.strftime("%d-%m-%Y"),
        "price": f"{event.price:.2f}",
    }
