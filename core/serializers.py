from rest_framework import serializers
from .models import Room

class RoomSerializer(serializers.ModelSerializer):
    host = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Room
        fields = '__all__'
        read_only_fields = ['host']