from django.shortcuts import get_object_or_404, render,redirect
from .forms import RoomForm
from django.http import HttpResponse
from .models import Room
from django.db.models import Q

def home(request):
    rooms = Room.objects.all().order_by('-created_at')[:4]
    context={
        'username':'Maitri',
        'rooms':rooms
    }
    return render(request, 'core/home.html',context)

def about(request):
    return render(request, 'core/about.html')

def create_room(request):
    if request.method == 'POST':
        form =RoomForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('room-list')
    else:
        form= RoomForm()
    context = {'form': form}
    return render(request, 'core/room_form.html', context)

def room_list(request):
    rooms =Room.objects.all()  # pylint: disable=no-member
    context= {'rooms': rooms}
    return render(request, 'core/room_list.html', context)

def update_room(request, pk):
    room= get_object_or_404(Room, id=pk)
    form =RoomForm(instance=room)
    if request.method == 'POST':
        form= RoomForm(request.POST, instance=room)
        if form.is_valid():
            form.save()
            return redirect('room-list')
    context ={'form': form}
    return render(request, 'core/room_form.html', context)

def delete_room(request, pk):
    room =get_object_or_404(Room, id=pk)
    if request.method == 'POST':
        room.delete()
        return redirect('room-list')
    context ={'room': room}
    return render(request, 'core/delete_room.html', context)

def room_list(request):
    q = request.GET.get('q', '')
    rooms = Room.objects.filter(
        Q(name__icontains=q) |
        Q(description__icontains=q)
    )
    context = {
        'rooms': rooms,
        'q': q}
    return render(request, 'core/room_list.html', context)