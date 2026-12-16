import re
from decimal import Decimal

from django import forms
from django.contrib.auth import authenticate
from PIL import Image

from .models import Event, Talk

DATE_INPUT = forms.TextInput(attrs={"placeholder": "дд-мм-гггг"})


class LoginForm(forms.Form):
    email = forms.CharField(label="Email", required=True, error_messages={"required": "Введите email"})
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput,
        required=True,
        error_messages={"required": "Введите пароль"},
    )

    def clean(self):
        data = super().clean()
        email = data.get("email")
        password = data.get("password")
        if email and password:
            user = authenticate(username=email, password=password)
            if user is None or not user.is_staff:
                self.add_error("email", "Неверный email или пароль")
                self.add_error("password", "Неверный email или пароль")
            else:
                self.user = user
        return data


class EventForm(forms.ModelForm):
    price = forms.CharField(
        label="Цена билета",
        widget=forms.TextInput(attrs={"placeholder": "100.00"}),
        error_messages={"required": "Укажите цену билета"},
    )
    start_date = forms.DateField(
        label="Дата начала",
        input_formats=["%d-%m-%Y"],
        widget=DATE_INPUT,
        error_messages={"required": "Укажите дату начала", "invalid": "Формат даты: дд-мм-гггг"},
    )
    end_date = forms.DateField(
        label="Дата окончания",
        input_formats=["%d-%m-%Y"],
        widget=DATE_INPUT,
        error_messages={"required": "Укажите дату окончания", "invalid": "Формат даты: дд-мм-гггг"},
    )
    capacity = forms.IntegerField(
        label="Вместимость зала (чел)",
        min_value=1,
        max_value=1000,
        error_messages={
            "required": "Укажите вместимость",
            "invalid": "Введите целое число",
            "max_value": "Не больше 1000 человек",
            "min_value": "Не меньше 1 человека",
        },
    )

    class Meta:
        model = Event
        fields = ["name", "description", "capacity", "price", "start_date", "end_date", "img"]
        error_messages = {
            "name": {"required": "Укажите название", "max_length": "Не больше 30 символов"},
            "description": {"max_length": "Не больше 100 символов"},
            "img": {"required": "Загрузите обложку", "invalid_image": "Файл не является изображением"},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["img"].required = self.instance.pk is None
        self.fields["img"].widget = forms.ClearableFileInput(attrs={"accept": ".jpg,.jpeg,image/jpeg"})
        if self.instance.pk:
            self.initial["start_date"] = self.instance.start_date.strftime("%d-%m-%Y")
            self.initial["end_date"] = self.instance.end_date.strftime("%d-%m-%Y")
            self.initial["price"] = f"{self.instance.price:.2f}"

    def clean_price(self):
        value = self.cleaned_data["price"].strip().replace(",", ".")
        if not re.fullmatch(r"\d+\.\d{2}", value):
            raise forms.ValidationError("Формат цены: хх.хх")
        price = Decimal(value)
        if price < 100:
            raise forms.ValidationError("Цена не может быть меньше 100")
        return price

    def clean_img(self):
        img = self.cleaned_data.get("img")
        if not img or not hasattr(img, "size"):
            return img
        if self.files.get("img") is None:
            return img
        if not img.name.lower().endswith((".jpg", ".jpeg")):
            raise forms.ValidationError("Обложка должна быть в формате JPG")
        if img.size > 2000 * 1024:
            raise forms.ValidationError("Размер обложки не больше 2000 Кб")
        img.seek(0)
        if Image.open(img).format != "JPEG":
            raise forms.ValidationError("Обложка должна быть в формате JPG")
        img.seek(0)
        return img

    def clean(self):
        data = super().clean()
        start = data.get("start_date")
        end = data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "Дата окончания раньше даты начала")
        return data


class TalkForm(forms.ModelForm):
    start_time = forms.TimeField(
        label="Время начала",
        input_formats=["%H:%M"],
        widget=forms.TextInput(attrs={"placeholder": "ЧЧ:ММ"}),
        error_messages={"required": "Укажите время начала", "invalid": "Формат времени: ЧЧ:ММ"},
    )
    duration = forms.IntegerField(
        label="Длительность, ч",
        min_value=1,
        max_value=4,
        error_messages={
            "required": "Укажите длительность",
            "invalid": "Введите целое число",
            "max_value": "Не больше 4 часов",
            "min_value": "Не меньше 1 часа",
        },
    )

    class Meta:
        model = Talk
        fields = ["title", "speaker", "start_time", "duration"]
        error_messages = {
            "title": {"required": "Укажите тему доклада", "max_length": "Не больше 50 символов"},
            "speaker": {"required": "Укажите описание или спикера"},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["start_time"] = self.instance.start_time.strftime("%H:%M")
