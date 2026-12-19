from django import forms

from images.formulaires import ImageNettoyeeMixin
from moderation.filtres import mots_trouves

from .models import Article, Commentaire, Signalement


class ArticleForm(ImageNettoyeeMixin, forms.ModelForm):
    class Meta:
        model = Article
        fields = ["titre", "resume", "image", "texte_alternatif", "contenu"]
        labels = {"image": "Image de tête"}
        help_texts = {
            "image": "Elle illustre l'article dans la liste et en haut de sa page. 5 Mo au plus.",
            "contenu": (
                "Le bouton image place une photo dans le texte. Pour une vidéo YouTube ou une "
                "publication LinkedIn, Instagram, TikTok, Facebook ou X, collez son adresse "
                "seule sur une ligne."
            ),
        }

    def clean(self):
        donnees = super().clean()
        texte = " ".join(
            [donnees.get("titre", ""), donnees.get("resume", ""), donnees.get("contenu", "")]
        )
        trouves = mots_trouves(texte)
        if trouves:
            raise forms.ValidationError(
                "Votre article contient un mot interdit : %(mots)s. Merci de le reformuler.",
                params={"mots": ", ".join(trouves)},
            )
        return donnees


class CommentaireForm(forms.ModelForm):
    class Meta:
        model = Commentaire
        fields = ["texte"]
        widgets = {"texte": forms.Textarea(attrs={"rows": 3})}
        labels = {"texte": "Votre commentaire"}

    def clean_texte(self):
        texte = self.cleaned_data["texte"]
        trouves = mots_trouves(texte)
        if trouves:
            raise forms.ValidationError(
                "Votre commentaire contient un mot interdit : %(mots)s. Merci de le reformuler.",
                params={"mots": ", ".join(trouves)},
            )
        return texte


class SignalementForm(forms.ModelForm):
    class Meta:
        model = Signalement
        fields = ["motif"]
