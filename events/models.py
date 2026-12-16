from django.db import models


class Event(models.Model):
    name = models.CharField("Название", max_length=30)
    description = models.CharField("Описание", max_length=100, blank=True)
    capacity = models.PositiveIntegerField("Вместимость зала")
    price = models.DecimalField("Цена билета", max_digits=10, decimal_places=2)
    start_date = models.DateField("Дата начала")
    end_date = models.DateField("Дата окончания")
    img = models.ImageField("Обложка", upload_to="covers/")
    thumb = models.ImageField("Миниатюра", upload_to="covers/", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_date", "id"]

    def __str__(self):
        return self.name

    def sold_count(self):
        return self.orders.filter(status__in=[Order.PENDING, Order.PAID]).count()

    def has_paid_tickets(self):
        return self.orders.filter(status=Order.PAID).exists()


class Talk(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="talks")
    title = models.CharField("Тема доклада", max_length=50)
    speaker = models.TextField("Описание/Спикер")
    start_time = models.TimeField("Время начала")
    duration = models.PositiveSmallIntegerField("Длительность, ч")

    class Meta:
        ordering = ["start_time", "id"]

    def __str__(self):
        return self.title


class Participant(models.Model):
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=100, blank=True)
    password = models.CharField(max_length=128)
    token = models.CharField(max_length=64, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email


class Order(models.Model):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"
    STATUSES = [
        (PENDING, "ожидает оплаты"),
        (PAID, "оплачено"),
        (FAILED, "ошибка оплаты"),
        (CANCELLED, "отменено"),
    ]

    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="orders")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="orders")
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)
    payment_id = models.CharField(max_length=64, unique=True)
    ticket_number = models.CharField(max_length=12, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.participant} — {self.event}"
