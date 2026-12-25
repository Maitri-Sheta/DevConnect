from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns= [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),


    path('rooms/', views.room_list, name='room-list'),
    path('create-room/', views.create_room, name='create-room'),
    path('update-room/<int:pk>/', views.update_room, name='update-room'),
    path('delete-room/<int:pk>/', views.delete_room, name='delete-room'),

    path('profile/', views.profile_page, name='profile'),
    path('register/', views.register, name='register'),
    path('login/',auth_views.LoginView.as_view(template_name='registration/login.html'),name='login'),
    path('logout/', auth_views.LogoutView.as_view(),name='logout'),


    path('join-room/<int:pk>/', views.join_room, name='join-room'),
    path('leave-room/<int:pk>/', views.leave_room, name='leave-room'),
    path('room/<int:pk>/',views.room_detail,name='room-detail'),
    path('room/<int:pk>/send-message/', views.send_message, name='send-message'),
    path('delete-message/<int:pk>/',views.delete_message,name='delete-message'),

    #path('api/rooms/', views.room_api, name='room-api'),
    path('api/rooms/',views.RoomList.as_view(),name='room-list-api'),
    path('api/rooms/<int:pk>/',views.RoomDetail.as_view(),name='room-detail-api'),
]