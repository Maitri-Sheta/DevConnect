from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.http import HttpResponse,HttpResponseNotFound
from django.shortcuts import get_object_or_404, redirect, render

from rest_framework.decorators import api_view
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .forms import RoomForm
from .models import Room, Message
from .serializers import RoomSerializer 


class RoomList(APIView):
    def get(self, request):
        rooms = Room.objects.all()
        serializer = RoomSerializer(rooms,many=True)
        return Response(serializer.data)

    def post(self,request):
        serializer =RoomSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors,status=status.HTTP_400BAD_REQUEST)




def home(request):
    rooms = Room.objects.select_related('host').prefetch_related('participants').order_by('-created_at')[:4]
    return render(request, 'core/home.html', {'rooms': rooms})

def about(request):
    return render(request, 'core/about.html')

def room_list(request):
    q = request.GET.get('q', '')
    rooms = Room.objects.filter(
        Q(name__icontains=q) | Q(description__icontains=q))
    return render(request, 'core/room_list.html', {'rooms': rooms, 'q': q})

@login_required(login_url='login')
def create_room(request):
    if request.method == 'POST':
        form = RoomForm(request.POST)
        if form.is_valid():
            room = form.save(commit=False)
            room.host = request.user
            room.save()
            return redirect('room-list')
    else:
        form = RoomForm()
    context = {'form': form}
    return render(request, 'core/room_form.html', context)

@login_required(login_url='login')
def update_room(request, pk):
    room = get_object_or_404(Room, pk=pk, host=request.user)
    if request.method == 'POST':
        form = RoomForm(request.POST, instance=room)
        if form.is_valid():
            form.save()
            return redirect('room-list')
    else:
        form = RoomForm(instance=room)
    return render(request, 'core/room_form.html', {'form': form})

@login_required(login_url='login')
def delete_room(request, pk):
    room = get_object_or_404(Room, pk=pk, host=request.user)
    if request.method == 'POST':
        room.delete()
        return redirect('room-list')
    return render(request, 'core/delete_room.html', {'room': room})

@login_required(login_url='login')
def profile_page(request):
    user = request.user
    rooms = Room.objects.filter(host=user).order_by('-created_at')
    context = {'user': user, 'rooms': rooms}
    return render(request, 'core/profile.html', context)

def register(request):
    if request.method =='POST':
        form =UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form =UserCreationForm()
    return render(request,'core/register.html',{'form': form})

@login_required(login_url='login')
def join_room(request, pk):
    room =get_object_or_404(Room, id=pk)
    if request.method =='POST':
        room.participants.add(request.user)
    return redirect('room-list')

@login_required(login_url='login')
def leave_room(request, pk):
    room=get_object_or_404(Room, id=pk)
    if request.method =='POST':
        room.participants.remove(request.user)
    return redirect('room-list')

@login_required(login_url='login')
def profile_page(request):
    user =request.user
    created_rooms = Room.objects.filter(host=user)
    joined_rooms = user.rooms.all()
    context = {
        'profile': user,
        'created_rooms': created_rooms,
        'joined_rooms': joined_rooms
    }
    return render(request, 'core/profile.html', context)

def room_detail(request, pk):
    room = get_object_or_404(Room.objects.prefetch_related('participants'), id=pk)
    message =room.message_set.select_related('user').order_by('-created_at')
    context={'room':room, 'messages':message}
    return render(request, 'core/room_detail.html',context)

@login_required(login_url='login')
def send_message(request, pk):
    room=get_object_or_404(Room, id=pk)
    if request.method=='POST':
        body=request.POST.get('body','').strip()
        if body:
            Message.objects.create(
                user=request.user, rooms=room, body=body,
            )
    return redirect('room-detail', pk=room.id)

@login_required(login_url='login')
def delete_message(request, pk):
    message=get_object_or_404(Message, id=pk)
    if request.method=='POST':
        if message.user!=request.user:
            return HttpResponseNotFound()
        room_id= message.rooms.id
        message.delete()
        return redirect('room-detail', pk=room_id)
    return redirect('room-detail', pk=message.room.id)

@api_view(['GET'])
def room_api(request):
    rooms =Room.objects.all()
    serializer =RoomSerializer(rooms,many=True)
    return Response(serializer.data)
