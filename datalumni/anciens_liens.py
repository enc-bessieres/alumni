"""
Les anciens liens de Datalumni (#159, docs/06-points-durs.md § 6).

Après la bascule, le domaine bessieres-alumni.org pointe vers le nouveau site : les liens déjà
partagés (profil sur LinkedIn, favori de l'annuaire) mènent à la page qui les remplace.

Les articles n'ont rien à faire ici : `/blog/<adresse>` existe déjà, et Django ajoute le « / »
final. Il suffit qu'un article repris à la main garde l'adresse qu'il avait chez Datalumni.
"""

from django.shortcuts import redirect

from membres.views import membres_de_l_annuaire


def profil(request, legacy_id):
    """
    `/profile/<identifiant Datalumni>` → la fiche du membre, retrouvé par son legacy_id.

    Seulement s'il est dans l'annuaire : un membre caché mène à l'annuaire, comme un identifiant
    inconnu. L'ancien lien ne révèle donc pas qu'un compte existe (règle 5). La fiche reste
    réservée aux membres validés : un visiteur passe d'abord par la connexion.

    Redirection temporaire (302) : le membre peut se cacher plus tard, le navigateur ne doit pas
    la garder en mémoire.
    """
    membre = membres_de_l_annuaire().filter(legacy_id=legacy_id).first()
    if membre is None:
        return redirect("membres:annuaire")
    return redirect("membres:fiche", pk=membre.pk)


def annuaire(request):
    """`/directory` → l'annuaire. Permanente (301) : cette adresse ne changera plus."""
    return redirect("membres:annuaire", permanent=True)
