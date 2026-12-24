from django.urls import path
from . import views

urlpatterns= [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),


    path('rooms/', views.room_list, name='room-list'),
    path('create-room/', views.create_room, name='create-room'),
    path('update-room/<int:pk>/', views.update_room, name='update-room'),

    path('delete-room/<int:pk>/', views.delete_room, name='delete-room'),
]