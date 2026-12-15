from django import forms

from .models import Evenement


class EvenementPropositionForm(forms.ModelForm):
    class Meta:
        model = Evenement
        fields = ["titre", "description", "date_debut", "date_fin", "lieu", "places"]
        widgets = {
            "date_debut": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "date_fin": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }
