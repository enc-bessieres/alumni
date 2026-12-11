from django import forms

from moderation.filtres import mots_trouves

from .models import Article, Commentaire, Signalement


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ["titre", "resume", "contenu"]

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
