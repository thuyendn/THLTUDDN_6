# FILE: views.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_http_methods
import json



# === THÊM 3 DÒNG NÀY (CHỈ CẦN THÊM, KHÔNG SỬA GÌ KHÁC) ===
import random
from django.core.mail import send_mail
from django.conf import settings
# =========================================================

otp_storage = {}

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return JsonResponse({
                'status': 'success',
                'redirect': reverse('index')
            })
        else:
            if User.objects.filter(username=username).exists():
                error = 'Mật khẩu không đúng!'
            else:
                error = 'Tài khoản không tồn tại! Vui lòng <a href="/register/">đ đăng ký</a>.'
            return JsonResponse({
                'status': 'error',
                'message': error
            }, status=400)

    return render(request, 'ticket/login.html')

def register_view(request):
    return render(request, 'ticket/register.html')

from django.contrib.auth import get_user_model
User = get_user_model()
@require_http_methods(["POST"])
def send_otp_view(request):
    email = request.POST.get('email')
    username = request.POST.get('username')
    phone = request.POST.get('phone')

    # === 1. KIỂM TRA THIẾU TRƯỜNG ===
    if not email or not username or not phone:
        return JsonResponse({'status': 'error', 'message': 'Thiếu thông tin bắt buộc!'})

    # === 2. KIỂM TRA TRÙNG EMAIL & USERNAME ===
    if User.objects.filter(email=email).exists():
        return JsonResponse({'status': 'error', 'message': 'Email đã được sử dụng!'})
    if User.objects.filter(username=username).exists():
        return JsonResponse({'status': 'error', 'message': 'Tên đăng nhập đã tồn tại!'})

    # === 3. TẠO OTP ===
    otp = str(random.randint(100000, 999999))
    otp_storage[email] = {'otp': otp, 'phone': phone}

    # === 4. GỬI EMAIL ===
    subject = 'Mã OTP Đăng Ký BusTicket'
    message = f'Mã OTP của bạn là: {otp}\nMã có hiệu lực trong 5 phút.'
    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,  # Cần cấu hình trong settings.py
            [email],
            fail_silently=False,
        )
    except Exception as e:
        # Xóa OTP nếu gửi mail lỗi
        otp_storage.pop(email, None)
        return JsonResponse({'status': 'error', 'message': 'Không thể gửi email. Vui lòng thử lại.'})

    # === 5. TRẢ KẾT QUẢ ===
    return JsonResponse({'status': 'ok', 'message': 'OTP đã được gửi!'})


from django.db import transaction
from django.db.utils import OperationalError
import time  # Để sleep retry
import re  # ← THÊM ĐỂ VALIDATE SĐT

@require_http_methods(["POST"])
def verify_otp_view(request):
    data = request.POST
    email = data.get('email')
    otp = data.get('otp')
    fullname = data.get('fullname')
    username = data.get('username')
    password = data.get('password')
    phone = data.get('phone')  # ← THÊM: Lấy phone từ form

    # ===============================

    # === GIỮ NGUYÊN BẢN GỐC ===
    stored = otp_storage.get(email)
    if not stored or stored.get('otp') != otp:
        return JsonResponse({'status': 'error', 'message': 'Mã OTP không đúng!'})
    if User.objects.filter(username=username).exists():
        return JsonResponse({'status': 'error', 'message': 'Tên đăng nhập đã tồn tại!'})

    if User.objects.filter(email=email).exists():
        return JsonResponse({'status': 'error', 'message': 'Email đã được sử dụng!'})

    # Retry 3 lần nếu lock
    for attempt in range(3):
        try:
            with transaction.atomic():
                # === SỬA: DÙNG CustomUser, THÊM phone ===
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=fullname
                )
                user.phone = phone  # ← LƯU SĐT VÀO DB
                user.save()
                # =======================================
            otp_storage.pop(email, None)
            return JsonResponse({'status': 'ok', 'message': 'Đăng ký thành công!'})
        except OperationalError as e:
            if 'locked' in str(e) and attempt < 2:
                time.sleep(0.5)  # Đợi 0.5s
            else:
                return JsonResponse({'status': 'error', 'message': 'Hệ thống bận. Thử lại sau!'}, status=503)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

# views.py (thay hàm search_trips)
import random
from django.http import JsonResponse
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from datetime import datetime, date
from .models import Trip  # .models → bustk.models nếu cần import tuyệt đối


@login_required(login_url='login')
def search_trips(request):
    # 1. Lấy tham số
    from_loc = request.GET.get('from_location', '').strip()
    to_loc = request.GET.get('to_location', '').strip()
    dep_date = request.GET.get('departure_date')  # YYYY-MM-DD
    passengers = int(request.GET.get('passengers', 1))

    # 2. Query ban đầu
    qs = Trip.objects.all()

    # 3. Áp dụng filter (giữ nguyên)
    if from_loc:
        qs = qs.filter(departure_location__icontains=from_loc)
    if to_loc:
        qs = qs.filter(arrival_location__icontains=to_loc)
    if dep_date:
        try:
            d = datetime.strptime(dep_date, '%Y-%m-%d').date()
            qs = qs.filter(departure_time__date=d)
        except ValueError:
            pass  # Ngày sai → bỏ qua

    qs = qs.order_by('departure_time')

    # 4. FALLBACK LOGIC: Nếu < 3 kết quả → mở rộng query
    trip_list = list(qs)
    if len(trip_list) < 3:  # Ngưỡng: ít hơn 3 → fallback
        print("Fallback: Mở rộng tìm kiếm...")  # Debug log
        # Mở rộng: Bỏ filter ngày, chỉ giữ địa điểm lỏng lẻo
        qs_fallback = Trip.objects.all()
        if from_loc or to_loc:  # Chỉ nếu có địa điểm
            if from_loc:
                qs_fallback = qs_fallback.filter(
                    Q(departure_location__icontains=from_loc) | Q(arrival_location__icontains=from_loc))
            if to_loc:
                qs_fallback = qs_fallback.filter(
                    Q(departure_location__icontains=to_loc) | Q(arrival_location__icontains=to_loc))
        else:
            # Không có địa điểm → top phổ biến theo ngày gần nhất
            today = date.today()
            qs_fallback = Trip.objects.filter(departure_time__date__gte=today).order_by('-id')[:20]

        qs_fallback = qs_fallback.order_by('departure_time')
        trip_list_fallback = list(qs_fallback)
        if len(trip_list_fallback) > 10:
            trip_list_fallback = random.sample(trip_list_fallback, 10)
        trip_list = trip_list + trip_list_fallback[:5]  # Kết hợp, giới hạn 5 fallback
        trip_list = list(set(trip_list))  # Loại trùng
        random.shuffle(trip_list)  # Random để đa dạng

    # 5. Giới hạn ≤10
    if len(trip_list) > 10:
        trip_list = random.sample(trip_list, 10)

    # 6. AJAX → JSON (sửa available_seats)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        data = [{
            'id': t.id,
            'departure_location': t.departure_location,
            'arrival_location': t.arrival_location,
            'departure_time': t.departure_time.isoformat(),
            'arrival_time': t.arrival_time.isoformat(),
            'vehicle_type': t.vehicle_type.capitalize(),
            'price': float(t.price),
            'available_seats': t.available_seats,  # SỬA: DÙNG PROPERTY
        } for t in trip_list]
        return JsonResponse({'trips': data, 'total_found': len(trip_list)})  # Thêm total_found cho UX

    # 7. Trang HTML
    context = {
        'trips': trip_list,
        'no_results': len(trip_list) == 0,  # Luôn False sau fallback
        'search_params': {
            'from_location': from_loc,
            'to_location': to_loc,
            'departure_date': dep_date,
            'passengers': passengers,
        }
    }
    return render(request, 'bustk/search_results.html', context)  # Thay 'ticket' → 'bustk' nếu cần



def logout_view(request):
    logout(request)
    return redirect('login')

@login_required(login_url='login')
def index(request):
    return render(request, 'ticket/index.html')

@login_required(login_url='login')
def trip_list(request):
    return render(request, 'ticket/trip_list.html')

# Trong views.py → hàm seat_selection
from django.contrib.auth.decorators import login_required

@login_required(login_url='login')
def seat_selection(request, seats_data=None, price=None):
    # ... (giữ nguyên logic ghế)

    context = {
        'seats_data': seats_data,
        'price': price,
        # THÊM DỮ LIỆU NGƯỜI DÙNG
        'user_fullname': request.user.get_full_name() or request.user.username,
        'user_phone': request.user.customuser.phone if hasattr(request.user, 'customuser') else '',
    }
    return render(request, 'ticket/seat_selection.html', context)
# views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.urls import reverse

@login_required(login_url='login')
def payment(request):
    # Lấy dữ liệu từ URL
    seats = request.GET.get('seats', '')
    from_loc = request.GET.get('from', '')
    to_loc = request.GET.get('to', '')
    date = request.GET.get('date', '')
    time = request.GET.get('time', '')
    price = request.GET.get('price', 0)

    if not seats:
        return redirect('seat_selection')  # Quay lại nếu không có ghế
    user = request.user
    user_fullname = user.get_full_name() or user.username
    user_phone = getattr(user, 'phone', '')
    user_email = user.email
    context = {
        'selected_seats': seats,
        'from_location': from_loc,
        'to_location': to_loc,
        'departure_date': date,
        'departure_time': time,
        'total_price': int(price) * len(seats.split(',')),
        'seat_list': seats.split(','),
        'user_fullname': user_fullname,
        'user_phone': user_phone,
        'user_email': user_email,
    }
    return render(request, 'ticket/payment.html', context)
@login_required(login_url='login')
def my_tickets(request):
    return render(request, 'ticket/my_tickets.html')

@login_required(login_url='login')
def schedules(request):
    return render(request, 'ticket/schedules.html')

@login_required(login_url='login')
def notifications(request):
    return render(request, 'ticket/notifications.html')

@login_required(login_url='login')
def messages(request):
    return render(request, 'ticket/messages.html')

@login_required(login_url='login')
def feedback(request):
    return render(request, 'ticket/feedback.html')

@login_required(login_url='login')
def notification_settings(request):
    return render(request, 'ticket/notification_settings.html')

import json
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from .models import UserEmail, CustomUser  # Import CustomUser nếu dùng profile = user.customuser

@login_required
@require_http_methods(["GET", "POST"])
def profile_settings(request):
    if request.method == 'POST':
        try:
            if request.headers.get('Content-Type') == 'application/json':
                data = json.loads(request.body)
            else:
                data = request.POST

            action = data.get('action')

            # === CẬP NHẬT PROFILE ===
            if action == 'update_profile':
                user = request.user  # Đây là CustomUser

                # Cập nhật username
                new_username = data.get('fullname', '').strip()
                if new_username and new_username != user.username:
                    if User.objects.filter(username=new_username).exclude(pk=user.pk).exists():
                        return JsonResponse({'status': 'error', 'message': 'Tên đăng nhập đã tồn tại!'}, status=400)
                    user.username = new_username

                # Các field trong CustomUser
                user.phone = data.get('phone') or None
                user.birthday = data.get('birthday') or None
                user.gender = data.get('gender') or None
                user.address = data.get('address') or None

                password = data.get('password')
                if password:
                    user.set_password(password)

                user.save()
                return JsonResponse({'status': 'success'})

            # === THÊM EMAIL ===
            elif action == 'add_email':
                email = data.get('email')
                if not email:
                    return JsonResponse({'status': 'error', 'message': 'Email không được để trống'}, status=400)

                if User.objects.filter(email=email).exists() or UserEmail.objects.filter(email=email).exists():
                    return JsonResponse({'status': 'error', 'message': 'Email đã được sử dụng!'}, status=400)

                UserEmail.objects.create(user=request.user, email=email)
                return JsonResponse({'status': 'success'})

            # === XÓA EMAIL ===
            elif action == 'delete_email':
                email_id = data.get('email_id')
                try:
                    email_obj = UserEmail.objects.get(id=email_id, user=request.user)
                    email_obj.delete()
                    return JsonResponse({'status': 'success'})
                except UserEmail.DoesNotExist:
                    return JsonResponse({'status': 'error', 'message': 'Email không tồn tại'}, status=400)

            return JsonResponse({'status': 'error', 'message': 'Yêu cầu không hợp lệ'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

    return render(request, 'ticket/profile_settings.html')