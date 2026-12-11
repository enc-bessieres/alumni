from django.contrib import admin
from django.utils.text import Truncator

from .models import Commentaire, Post


@admin.action(description="Retirer les posts sélectionnés")
def retirer(modeladmin, request, queryset):
    for post in queryset:
        post.retire = True
        post.save()
        modeladmin.log_change(request, post, "Post retiré du fil.")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["auteur", "extrait", "retire", "cree_le"]
    list_filter = ["retire"]
    search_fields = ["texte"]
    readonly_fields = ["auteur", "texte", "cree_le", "modifie_le"]
    actions = [retirer]

    @admin.display(description="texte")
    def extrait(self, post):
        return Truncator(post.texte).chars(60)


@admin.action(description="Retirer les commentaires sélectionnés")
def retirer_commentaires(modeladmin, request, queryset):
    for commentaire in queryset:
        commentaire.retire = True
        commentaire.save()
        modeladmin.log_change(request, commentaire, "Commentaire retiré.")


@admin.register(Commentaire)
class CommentaireAdmin(admin.ModelAdmin):
    list_display = ["auteur", "extrait", "post", "retire", "cree_le"]
    list_filter = ["retire"]
    search_fields = ["texte"]
    readonly_fields = ["post", "auteur", "texte", "cree_le", "modifie_le"]
    actions = [retirer_commentaires]

    @admin.display(description="texte")
    def extrait(self, commentaire):
        return Truncator(commentaire.texte).chars(60)
