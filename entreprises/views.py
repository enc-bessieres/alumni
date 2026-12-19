"""
Les pages entreprises : pour chaque entreprise, les membres qui y travaillent ou y sont passés
et ses offres en cours. Aucune table : tout est déduit du parcours des membres
(membres.Experience) et des offres publiées, regroupés par le nom de l'entreprise.
"""

from collections import Counter

from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import render
from django.utils.http import urlencode
from django.utils.text import slugify
from django.views.decorators.http import require_GET

from membres.droits import reserve_aux_membres_valides
from membres.models import Experience
from membres.views import membres_de_l_annuaire
from offres.views import offres_publiees

from .models import Fiche

ENTREPRISES_PAR_PAGE = 30


def cle(nom):
    """« Société Générale » et « societe generale » sont la même entreprise, et la même adresse."""
    return slugify(nom)


def experiences_visibles():
    """Le parcours des seuls membres de l'annuaire (règle 5), poste actuel d'abord."""
    return (
        Experience.objects.filter(membre__in=membres_de_l_annuaire())
        .select_related("membre")
        .order_by("fin", "-debut", "pk")
    )


def entreprises():
    """Toutes les entreprises du réseau, par leur clé : nom, membres, membres en poste, offres."""
    trouvees = {}

    def fiche(nom):
        return trouvees.setdefault(
            cle(nom), {"noms": Counter(), "membres": set(), "en_poste": set(), "offres": 0}
        )

    lignes = experiences_visibles().values_list("organisation", "membre_id", "fin")
    for nom, membre, fin in lignes:
        if not cle(nom):
            continue
        entreprise = fiche(nom)
        entreprise["noms"][nom.strip()] += 1
        entreprise["membres"].add(membre)
        if fin is None:
            entreprise["en_poste"].add(membre)
    for nom in offres_publiees().values_list("organisation", flat=True):
        if cle(nom):
            entreprise = fiche(nom)
            entreprise["noms"][nom.strip()] += 1
            entreprise["offres"] += 1
    return [
        {
            "slug": slug,
            # L'écriture la plus fréquente du nom.
            "nom": entreprise["noms"].most_common(1)[0][0],
            "nb_membres": len(entreprise["membres"]),
            "nb_en_poste": len(entreprise["en_poste"]),
            "nb_offres": entreprise["offres"],
        }
        for slug, entreprise in trouvees.items()
    ]


@require_GET
@reserve_aux_membres_valides
def liste(request):
    """Les entreprises où le réseau est présent, les plus représentées d'abord. ?q= cherche."""
    q = request.GET.get("q", "").strip()[:100]
    toutes = entreprises()
    if q:
        toutes = [e for e in toutes if cle(q) in e["slug"]]
    toutes.sort(key=lambda e: (-e["nb_en_poste"], -e["nb_membres"], -e["nb_offres"], e["nom"]))
    page = Paginator(toutes, ENTREPRISES_PAR_PAGE).get_page(request.GET.get("page"))
    return render(request, "entreprises/liste.html", {"page": page, "q": q, "total": len(toutes)})


def liens_officiels(nom, fiche):
    """Les pages de l'entreprise sur Pappers et societe.com (données légales publiques).

    Avec le SIREN de la fiche, Pappers ouvre la bonne société ; sinon, une recherche par le nom.
    """
    recherche = urlencode({"q": nom})
    pappers = (
        f"https://www.pappers.fr/entreprise/{fiche.siren}"
        if fiche and fiche.siren
        else f"https://www.pappers.fr/recherche?{recherche}"
    )
    # Vérifié le 20 décembre 2026 : l'ancienne adresse (cgi-bin/search?champs=) perd la recherche.
    societe = f"https://www.societe.com/recherche?{recherche}"
    return {"pappers": pappers, "societe": societe}


def services(en_poste, contacts):
    """Les membres en poste et les contacts de l'école, rangés par service.

    Vide si personne n'a indiqué de service : la page garde alors sa liste simple. Les membres
    sans service vont dans « Autres services », en dernier.
    """
    ranges = {}

    def service(nom):
        return ranges.setdefault(slugify(nom), {"nom": nom, "contacts": [], "experiences": []})

    for contact in contacts:
        service(contact.service.strip())["contacts"].append(contact)
    sans_service = []
    for experience in en_poste:
        if slugify(experience.service):
            service(experience.service.strip())["experiences"].append(experience)
        else:
            sans_service.append(experience)
    if not ranges:
        return []
    resultat = sorted(ranges.values(), key=lambda s: slugify(s["nom"]))
    if sans_service:
        resultat.append({"nom": "Autres services", "contacts": [], "experiences": sans_service})
    return resultat


@require_GET
@reserve_aux_membres_valides
def detail(request, slug):
    experiences = [e for e in experiences_visibles() if cle(e.organisation) == slug]
    offres = [offre for offre in offres_publiees() if cle(offre.organisation) == slug]
    fiche = Fiche.objects.filter(cle=slug).prefetch_related("contacts").first()
    if not experiences and not offres and fiche is None:
        raise Http404
    noms = Counter(e.organisation.strip() for e in experiences) or Counter(
        offre.organisation.strip() for offre in offres
    )
    nom = fiche.nom if fiche else noms.most_common(1)[0][0]
    # Un membre n'apparaît qu'une fois, avec son poste le plus récent dans l'entreprise.
    en_poste, passes, vus = [], [], set()
    for experience in experiences:
        if experience.membre_id not in vus:
            vus.add(experience.membre_id)
            (en_poste if experience.poste_actuel else passes).append(experience)
    contexte = {
        "nom": nom,
        "fiche": fiche,
        "liens": liens_officiels(nom, fiche),
        "services": services(en_poste, fiche.contacts.all() if fiche else []),
        "en_poste": en_poste,
        "passes": passes,
        "offres": offres,
        "villes": [v for v, _ in Counter(e.lieu for e in experiences if e.lieu).most_common(3)],
    }
    return render(request, "entreprises/detail.html", contexte)
