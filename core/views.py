from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.http import HttpResponseNotFound
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from django_filters.rest_framework import DjangoFilterBackend

from rest_framework.decorators import api_view
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework import generics,mixins
from rest_framework.filters import SearchFilter, OrderingFilter

from .forms import RoomForm
from .models import Room, Message
from .serializers import RoomSerializer
from .permissions import IsRoomHostOrReadOnly
from .pagination import RoomPagination
from .throttles import RoomRateThrottle

# class RoomList(mixins.ListModelMixin,mixins.CreateModelMixin,generics.GenericAPIView):
#     queryset=Room.objects.all()
#     serializer_class=RoomSerializer
#     permission_classes=[IsAuthenticatedOrReadOnly]
    
#     # def get(self, request, *args, **kwargs):
#     #     return self.list(request, *args, **kwargs)

#     # def post(self, request, *args, **kwargs):
#     #     return self.create(request, *args, **kwargs)

#     # def perform_create(self, serializer):
#     #     serializer.save(host=self.request.user)


class RoomList(generics.ListCreateAPIView):
    queryset=Room.objects.all().order_by('id')
    serializer_class=RoomSerializer
    throttle_classes = [RoomRateThrottle]
    throttle_scope='room_create'
    pagination_class=RoomPagination
    permission_classes = [IsAuthenticatedOrReadOnly]

    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['name']
    search_fields = ['name', 'description']
    ordering_fields = ['name']

    def perform_create(self, serializer):
        serializer.save(host=self.request.user)


   

# class RoomDetail(mixins.RetrieveModelMixin,mixins.UpdateModelMixin,mixins.DestroyModelMixin,generics.GenericAPIView):
#     queryset = Room.objects.all()
#     serializer_class = RoomSerializer
#     permission_classes = [
#         IsAuthenticatedOrReadOnly,
#         IsRoomHostOrReadOnly
#     ]

#     def get(self, request, *args, **kwargs):
#         return self.retrieve(request, *args, **kwargs)

#     def put(self, request, *args, **kwargs):
#         return self.update(request, *args, **kwargs)

#     def patch(self, request, *args, **kwargs):
#         return self.partial_update(request, *args, **kwargs)

#     def delete(self, request, *args, **kwargs):
#         return self.destroy(request, *args, **kwargs)


class RoomDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = Room.objects.all()
    serializer_class = RoomSerializer
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsRoomHostOrReadOnly
    ]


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
@require_http_methods(["GET", "POST"])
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
@require_http_methods(["GET", "POST"])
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

@api_view(['GET','POST'])
def room_api(request):
    rooms =Room.objects.all()
    serializer =RoomSerializer(rooms,many=True)
    return Response(serializer.data)
