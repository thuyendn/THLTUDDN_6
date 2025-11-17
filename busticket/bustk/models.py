from django.db import models
from django.contrib.auth.models import User

# FILE: models.py (app bustk)

from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('admin', 'Quản trị viên'),
        ('user', 'Người dùng'),
    ]
    phone = models.CharField(max_length=15, blank=True, null=True)
    birthday = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=[('male', 'Nam'), ('female', 'Nữ'), ('other', 'Khác')], blank=True)
    address = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')

    # THÊM 2 DÒNG NÀY ĐỂ TRÁNH XUNG ĐỘT
    groups = models.ManyToManyField(
        'auth.Group',
        related_name='customuser_set',  # ← THAY ĐỔI TÊN
        blank=True,
        help_text='The groups this user belongs to.',
        verbose_name='groups',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='customuser_set',  # ← CÙNG TÊN VỚI TRÊN
        blank=True,
        help_text='Specific permissions for this user.',
        verbose_name='user permissions',
    )

    def __str__(self):
        return self.username

    def is_admin(self):
        return self.role == 'admin'


class Trip(models.Model):
    VEHICLE_TYPES = [
        ('limousine', 'Limousine'),
        ('giuong', 'Giường'),
    ]

    departure_location = models.CharField(max_length=100)
    arrival_location = models.CharField(max_length=100)
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    vehicle_type = models.CharField(max_length=20, choices=VEHICLE_TYPES)
    total_seats = models.IntegerField(default=40)   # ← Chỉ 1 dòng
    price = models.DecimalField(max_digits=10, decimal_places=0)

    @property
    def available_seats(self):
        booked = Ticket.objects.filter(trip=self, status__in=['upcoming', 'completed']).count()
        return max(self.total_seats - booked, 0)

class Ticket(models.Model):
    STATUS_CHOICES = [
        ('upcoming', 'Sắp đi'),
        ('completed', 'Đã đi'),
        ('cancelled', 'Đã hủy'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE)
    seat_number = models.CharField(max_length=5)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='upcoming')
    booking_date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Ticket {self.id} - {self.user.username}"


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user.username}"


class Message(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    sender_name = models.CharField(max_length=100, default='BusTicket Support')
    content = models.TextField()
    is_from_user = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Message from {self.sender_name} to {self.user.username}"


class Feedback(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE)
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])
    title = models.CharField(max_length=200)
    content = models.TextField()
    image = models.ImageField(upload_to='feedbacks/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Feedback from {self.user.username} - {self.rating} stars"


class UserEmail(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='extra_emails')
    email = models.EmailField(unique=True)
    added_at = models.DateTimeField(auto_now_add=True)
    is_primary = models.BooleanField(default=False)  # Chỉ 1 email chính

    def __str__(self):
        return self.email

    class Meta:
        ordering = ['-is_primary', '-added_at']