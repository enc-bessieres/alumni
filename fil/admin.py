from django.contrib import admin
from django.db.models import Count
from django.utils.text import Truncator

from .models import Commentaire, Post, Signalement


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


@admin.action(description="Marquer comme traités")
def marquer_traites(modeladmin, request, queryset):
    queryset.update(traite=True)


@admin.action(description="Retirer les contenus signalés")
def retirer_les_contenus(modeladmin, request, queryset):
    """Retire le post ou le commentaire du site (il reste en base), et classe le signalement."""
    for signalement in queryset:
        cible = signalement.cible
        cible.retire = True
        cible.save()
        modeladmin.log_change(request, signalement, f"Contenu retiré : {cible}")
    queryset.update(traite=True)


@admin.register(Signalement)
class SignalementAdmin(admin.ModelAdmin):
    """Posts et commentaires signalés par les membres : les plus signalés d'abord."""

    list_display = ["sorte", "extrait", "nombre", "membre", "motif", "traite", "cree_le"]
    list_display_links = ["extrait"]
    list_filter = ["traite"]
    readonly_fields = ["post", "commentaire", "commentaire_article", "membre", "motif", "cree_le"]
    actions = [marquer_traites, retirer_les_contenus]

    def get_queryset(self, request):
        # Pas super().get_queryset() : il trierait par « nb » avant que l'annotation existe.
        return Signalement.objects.select_related(
            "post", "commentaire", "commentaire_article", "membre"
        ).annotate(
            nb=Count("post__signalements", distinct=True)
            + Count("commentaire__signalements", distinct=True)
            + Count("commentaire_article__signalements", distinct=True)
        )

    def get_ordering(self, request):
        return ["traite", "-nb", "-cree_le"]

    @admin.display(description="contenu")
    def sorte(self, signalement):
        if signalement.post_id:
            return "Post"
        return "Commentaire de post" if signalement.commentaire_id else "Commentaire d'article"

    @admin.display(description="texte")
    def extrait(self, signalement):
        return Truncator(signalement.cible.texte).chars(80)

    @admin.display(description="signalements", ordering="nb")
    def nombre(self, signalement):
        return signalement.nb

    def has_add_permission(self, request):
        return False
