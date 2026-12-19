"""
Les groupes de promo : un groupe par diplôme et par année de sortie, créé par le site, où chaque
membre est inscrit d'office d'après son parcours (referentiels.Formation). Un nouvel inscrit
retrouve ainsi sa classe dès sa première visite, sans rien chercher.
"""

from membres.views import membres_de_l_annuaire
from referentiels.models import Formation

from .models import Adhesion, Depart, Groupe


def groupe_de_promo(diplome, promo):
    groupe, _ = Groupe.objects.get_or_create(
        diplome=diplome,
        promo=promo,
        defaults={
            "nom": f"{diplome.nom} · Promo {promo}",
            "description": (
                f"Les étudiants et les anciens du {diplome.nom}, promo {promo}. "
                "Le site vous y a inscrit d'après votre parcours : vous pouvez le quitter."
            ),
            "couleur": (
                Groupe.Couleur.BLEU if diplome.niveau.nom == "BTS" else Groupe.Couleur.VERT
            ),
            "statut": Groupe.Statut.VALIDE,
        },
    )
    return groupe


def inscrire(membres=None):
    """
    Inscrit ces membres (tous, par défaut) dans leurs groupes de promo. Renvoie le nombre
    d'adhésions créées. Peut être rejoué : rien n'est créé deux fois.

    Seuls les membres de l'annuaire sont inscrits : la liste des membres d'un groupe montre des
    noms, et celui qui s'est retiré de l'annuaire (règle 5) ne doit pas y apparaître d'office.
    """
    visibles = membres_de_l_annuaire()
    if membres is not None:
        visibles = visibles.filter(pk__in=membres)
    formations = (
        Formation.objects.filter(membre__in=visibles, promo__isnull=False)
        .select_related("diplome__niveau")
        .order_by("pk")
    )
    partis = set(Depart.objects.filter(membre__in=visibles).values_list("groupe_id", "membre_id"))
    groupes = {}
    adhesions = {}
    for formation in formations:
        cle = (formation.diplome_id, formation.promo)
        if cle not in groupes:
            groupes[cle] = groupe_de_promo(formation.diplome, formation.promo)
        paire = (groupes[cle].pk, formation.membre_id)
        if paire not in partis:
            adhesions[paire] = Adhesion(groupe=groupes[cle], membre_id=formation.membre_id)
    deja = set(
        Adhesion.objects.filter(groupe__in=groupes.values()).values_list("groupe_id", "membre_id")
    )
    nouvelles = [adhesion for paire, adhesion in adhesions.items() if paire not in deja]
    Adhesion.objects.bulk_create(nouvelles, ignore_conflicts=True)
    return len(nouvelles)
