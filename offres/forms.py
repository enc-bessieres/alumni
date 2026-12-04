from django import forms

from referentiels.models import TypeDeContrat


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
