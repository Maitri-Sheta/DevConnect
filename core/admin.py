from django.contrib import admin
from .models import Room,Message

@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display= ('name','description','created_at')
    search_fields =('name','description')
    list_filter=('created_at',)

admin.site.register(Message)