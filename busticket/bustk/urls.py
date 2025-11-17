from django.urls import path
from . import views

urlpatterns = [
    # Authentication
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('send-otp/', views.send_otp_view, name='send_otp'),
    path('verify-otp/', views.verify_otp_view, name='verify_otp'),
    # Main Pages
    path('', views.index, name='index'),
    path('trip-list/', views.trip_list, name='trip_list'),
    path('seat-selection/', views.seat_selection, name='seat_selection'),
    path('payment/', views.payment, name='payment'),
    path('my-tickets/', views.my_tickets, name='my_tickets'),
    path('schedules/', views.schedules, name='schedules'),

    # User Features
    path('notifications/', views.notifications, name='notifications'),
    path('messages/', views.messages, name='messages'),
    path('feedback/', views.feedback, name='feedback'),

    path('logout/', views.logout_view, name='logout'),

    path('search/', views.search_trips, name='search_trips'),

    path('notification-settings/', views.notification_settings, name='notification_settings'),
    path('profile-settings/', views.profile_settings, name='profile_settings'),
]
