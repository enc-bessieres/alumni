from django import forms

from images.outils import verifier_taille

from .models import LONGUEUR_MAX


class NouveauMessage(forms.Form):
    texte = forms.CharField(
        label="Votre message",
        max_length=LONGUEUR_MAX,
        required=False,
        widget=forms.Textarea(attrs={"rows": 1, "placeholder": "Écrire un message…"}),
    )
    image = forms.ImageField(
        label="Joindre une image",
        required=False,
        validators=[verifier_taille],
        widget=forms.ClearableFileInput(attrs={"accept": "image/*"}),
    )

    def clean(self):
        donnees = super().clean()
        if not donnees.get("texte", "").strip() and not donnees.get("image"):
            raise forms.ValidationError("Écrivez un message ou joignez une image.")
        return donnees
