from django.forms import ModelForm, Textarea, TextInput
from .models import Room


class RoomForm(ModelForm):

    class Meta:
        model = Room
        fields = ('name', 'description')
        widgets = {
            'name': TextInput(attrs={
                'placeholder': 'e.g. Django Developers',
                'autocomplete': 'off',
            }),
            'description': Textarea(attrs={
                'placeholder': 'What will people discuss in this room?',
                'rows': 5,
            }),
        }