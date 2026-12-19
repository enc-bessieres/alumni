from django import forms

from moderation.filtres import mots_trouves

from .models import Groupe


class GroupeForm(forms.ModelForm):
    class Meta:
        model = Groupe
        fields = ["nom", "description", "couleur"]
        labels = {"nom": "Nom du groupe", "couleur": "Couleur de la bannière"}
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "couleur": forms.RadioSelect,
        }

    def clean(self):
        donnees = super().clean()
        # La même liste noire que les posts et les articles.
        mots = mots_trouves(f"{donnees.get('nom', '')} {donnees.get('description', '')}")
        if mots:
            raise forms.ValidationError(
                "Votre groupe contient un mot interdit : %(mots)s. Merci de le reformuler.",
                params={"mots": ", ".join(mots)},
            )
        return donnees
