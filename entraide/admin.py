# Droits : permissions du groupe Administrateur, dans membres/droits.py (règle 3).
from django.contrib import admin

from .models import Aide, Demande, Sorte


class AideInline(admin.TabularInline):
    model = Aide
    extra = 0
    readonly_fields = ["aidant", "remerciee", "cree_le"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.action(description="Retirer les demandes sélectionnées")
def retirer(modeladmin, request, queryset):
    queryset.update(retire=True)


@admin.register(Demande)
class DemandeAdmin(admin.ModelAdmin):
    list_display = ["__str__", "reglee", "retire", "cree_le"]
    list_filter = ["sorte", "reglee", "retire"]
    search_fields = ["texte", "auteur__nom", "auteur__prenom"]
    readonly_fields = ["auteur", "cree_le"]
    inlines = [AideInline]
    actions = [retirer]

    def has_add_permission(self, request):
        return False


@admin.register(Sorte)
class SorteAdmin(admin.ModelAdmin):
    """Les sortes proposées dans « De quoi avez-vous besoin ? » : l'école les ajuste ici."""

    list_display = ["nom", "court", "symbole", "ordre"]
    list_editable = ["ordre"]

    def get_prepopulated_fields(self, request, obj=None):
        # À la création, le code se remplit tout seul d'après le nom.
        return {} if obj else {"code": ["nom"]}

    def get_readonly_fields(self, request, obj=None):
        # Le code est l'identifiant de la sorte : il ne change plus après la création.
        return ["code"] if obj else []
