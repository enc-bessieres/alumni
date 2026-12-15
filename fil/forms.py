from django import forms

from moderation.filtres import mots_trouves

from .models import Commentaire, Post


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ["texte"]
        widgets = {"texte": forms.Textarea(attrs={"rows": 4})}
        labels = {"texte": "Votre message"}

    def clean_texte(self):
        texte = self.cleaned_data["texte"]
        trouves = mots_trouves(texte)
        if trouves:
            raise forms.ValidationError(
                "Votre message contient un mot interdit : %(mots)s. Merci de le reformuler.",
                params={"mots": ", ".join(trouves)},
            )
        return texte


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
