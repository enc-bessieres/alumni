from django.contrib import admin
from django.utils.text import Truncator

from .models import Post


@admin.action(description="Retirer les posts sélectionnés")
def retirer(modeladmin, request, queryset):
    for post in queryset:
        post.retire = True
        post.save()
        modeladmin.log_change(request, post, "Post retiré du fil.")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["extrait", "auteur", "retire", "cree_le"]
    list_filter = ["retire"]
    search_fields = ["texte"]
    readonly_fields = ["auteur", "texte", "cree_le", "modifie_le"]
    actions = [retirer]

    @admin.display(description="texte")
    def extrait(self, post):
        return Truncator(post.texte).chars(60)
