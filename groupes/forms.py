from django import forms

from moderation.filtres import mots_trouves
from referentiels.models import Diplome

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


class ClassesForm(forms.Form):
    """Un enseignant choisit un diplôme et des années : il rejoint les promos correspondantes."""

    diplome = forms.ModelChoiceField(label="Diplôme", queryset=Diplome.objects.all())
    debut = forms.IntegerField(label="De la promo", min_value=1950, max_value=2100)
    fin = forms.IntegerField(
        label="à la promo",
        min_value=1950,
        max_value=2100,
        required=False,
        help_text="Laissez vide pour une seule promo.",
    )

    def clean(self):
        donnees = super().clean()
        debut, fin = donnees.get("debut"), donnees.get("fin")
        if debut and fin and fin < debut:
            raise forms.ValidationError("La dernière promo ne peut pas précéder la première.")
        return donnees
