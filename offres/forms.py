from django import forms
from django.utils import timezone

from referentiels.models import TypeDeContrat

from .models import Alerte, Offre


class FiltresOffres(forms.Form):
    """
    La recherche et les filtres de la liste des offres. Ils arrivent dans l'adresse
    (?q=…&contrat=…&lieu=…) : une recherche se partage par un simple lien.
    Tous les champs sont facultatifs.
    """

    q = forms.CharField(label="Mot-clé", required=False, max_length=100)
    contrat = forms.ModelChoiceField(
        label="Type de contrat",
        required=False,
        queryset=TypeDeContrat.objects.all(),
        empty_label="Tous",
    )
    lieu = forms.CharField(label="Lieu", required=False, max_length=100)


class OffreForm(forms.ModelForm):
    """
    Le dépôt et la modification d'une offre par son auteur. Ni le statut ni l'auteur n'y figurent :
    la vue les pose, donc une requête forgée ne peut ni publier une offre ni changer son auteur.
    """

    class Meta:
        model = Offre
        fields = [
            "titre",
            "organisation",
            "type_de_contrat",
            "secteur",
            "lieu",
            "description",
            "remuneration",
            "experience",
            "date_limite",
            "email_contact",
            "lien_candidature",
        ]
        # Le calendrier du navigateur n'accepte que le format AAAA-MM-JJ.
        widgets = {"date_limite": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def clean_date_limite(self):
        # Une offre déjà expirée serait validée, puis jamais visible dans la liste.
        date_limite = self.cleaned_data["date_limite"]
        if date_limite and date_limite < timezone.localdate():
            raise forms.ValidationError("La date limite est déjà passée.")
        return date_limite


class AlerteForm(forms.ModelForm):
    """Les critères d'une alerte : les mêmes que les filtres de la liste, tous facultatifs."""

    class Meta:
        model = Alerte
        fields = ["q", "contrat", "lieu"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["contrat"].empty_label = "Tous"
