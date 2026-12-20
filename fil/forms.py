from django import forms

from moderation.filtres import mots_trouves

from .models import Choix, Commentaire, Post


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


REPONSES = ["choix_1", "choix_2", "choix_3", "choix_4"]


class PublierForm(PostForm):
    """
    Le formulaire de publication : un post, avec au besoin un sondage (deux à quatre
    réponses). Sans réponse remplie, c'est un post ordinaire.
    """

    choix_1 = forms.CharField(label="Réponse 1", max_length=80, required=False)
    choix_2 = forms.CharField(label="Réponse 2", max_length=80, required=False)
    choix_3 = forms.CharField(label="Réponse 3 (facultative)", max_length=80, required=False)
    choix_4 = forms.CharField(label="Réponse 4 (facultative)", max_length=80, required=False)

    @property
    def champs_du_sondage(self):
        return [self[nom] for nom in REPONSES]

    @property
    def reponses(self):
        return [self.cleaned_data[nom].strip() for nom in REPONSES if self.cleaned_data.get(nom)]

    def clean(self):
        donnees = super().clean()
        reponses = self.reponses
        if len(reponses) == 1:
            self.add_error("choix_2", "Un sondage a besoin d'au moins deux réponses.")
        elif len({reponse.casefold() for reponse in reponses}) < len(reponses):
            self.add_error("choix_1", "Deux réponses du sondage sont identiques.")
        trouves = mots_trouves(" ".join(reponses))
        if trouves:
            self.add_error(
                "choix_1",
                f"Le sondage contient un mot interdit : {', '.join(trouves)}. "
                "Merci de le reformuler.",
            )
        return donnees

    def publier(self, auteur, groupe=None):
        post = self.save(commit=False)
        post.auteur = auteur
        post.groupe = groupe
        post.save()
        Choix.objects.bulk_create(Choix(post=post, texte=texte) for texte in self.reponses)
        return post

    @property
    def premiere_erreur(self):
        return next(iter(self.errors.values()))[0]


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
