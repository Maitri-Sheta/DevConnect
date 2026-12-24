from django.shortcuts import render
from django.http import HttpResponse

def home(request):

    rooms=['Python','Django','JavaScript','React']
    context={
        'username':'Maitri',
        'rooms':rooms
    }
    return render(request, 'core/home.html',context)

def about(request):
    return render(request, 'core/about.html')
