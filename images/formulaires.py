from django import forms
from django.core.files.uploadedfile import UploadedFile

from .outils import nettoyer_image, verifier_taille


class ImageNettoyeeMixin:
    """
    Pour un formulaire qui a un champ « image » et un champ « texte_alternatif » : l'image
    est limitée à 5 Mo, débarrassée de ses métadonnées, et doit être décrite.
    """

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if isinstance(image, UploadedFile):
            verifier_taille(image)
            return nettoyer_image(image)
        return image

    def clean(self):
        donnees = super().clean()
        if donnees.get("image") and not donnees.get("texte_alternatif"):
            self.add_error("texte_alternatif", "Décrivez l'image en une phrase.")
        return donnees


class EnvoiImageForm(ImageNettoyeeMixin, forms.Form):
    """L'image qu'un membre place dans le texte d'un article, depuis l'éditeur."""

    image = forms.ImageField(label="Image", help_text="JPEG, PNG ou WebP, 5 Mo au plus.")
    texte_alternatif = forms.CharField(
        label="Texte alternatif",
        max_length=200,
        help_text="Décrivez l'image pour les personnes qui ne la voient pas.",
    )
    legende = forms.CharField(label="Légende", max_length=200, required=False)
