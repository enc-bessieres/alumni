from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Exists, F, Max, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.cache import patch_vary_headers
from django.utils.http import urlencode
from django.views.decorators.http import require_GET, require_http_methods

from entraide.models import nb_coups_de_main
from referentiels.models import Formation

from .completude import completude
from .droits import reserve_aux_membres_connectes, reserve_aux_membres_valides
from .forms import FiltresAnnuaire, ParametresForm, ParcoursFormSet, PhotoForm, SituationForm
from .models import Experience, Membre

MEMBRES_PAR_PAGE = 25


def membres_de_l_annuaire():
    """
    Les membres qu'on a le droit de montrer : validés, actifs, qui l'ont choisi (règle 5), et
    dont le compte est activé (un compte importé jamais activé reste caché, #85).
    """
    membres = Membre.objects.filter(
        visible_dans_annuaire=True,
        is_active=True,
        compte_active=True,
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )
    # pk en dernier : deux homonymes gardent le même ordre d'une page à l'autre.
    return membres.order_by("nom", "prenom", "pk")


def formations_completes():
    """Les formations avec leur diplôme et leur site, chargés en une requête (pas de N+1)."""
    return Prefetch("formations", queryset=Formation.objects.select_related("diplome", "site"))


def filtrer(membres, filtres):
    """Applique la recherche et les filtres (des valeurs déjà validées par le formulaire)."""
    # Chaque mot doit se trouver dans le prénom ou le nom, sans tenir compte des accents ni des
    # majuscules : « lea martin » trouve « Léa Martin ». L'ORM passe les mots en paramètres de
    # la requête, jamais collés dans le SQL (règle 4).
    # Le mot peut aussi être un poste ou une entreprise du parcours : « audit », « SNCF ».
    # Exists, et pas une jointure : un membre qui a deux postes « audit » ne sort qu'une fois.
    for mot in filtres.get("q", "").split():
        postes = Experience.objects.filter(membre=OuterRef("pk")).filter(
            Q(intitule__unaccent__icontains=mot) | Q(organisation__unaccent__icontains=mot)
        )
        membres = membres.filter(
            Q(prenom__unaccent__icontains=mot) | Q(nom__unaccent__icontains=mot) | Exists(postes)
        )
    if filtres.get("categorie"):
        membres = membres.filter(categorie=filtres["categorie"])

    # Diplôme, site et promo doivent être ceux d'UNE MÊME formation : « BTS SIO, promo 2020 »
    # ne doit pas trouver un membre qui a un BTS SIO en 2012 et un DCG en 2020.
    conditions = {
        champ: filtres[champ] for champ in ("diplome", "site", "promo") if filtres.get(champ)
    }
    if conditions:
        formations = Formation.objects.filter(membre=OuterRef("pk"), **conditions)
        membres = membres.filter(Exists(formations))  # Exists : chaque membre une seule fois

    if filtres.get("secteur"):
        membres = membres.filter(secteur=filtres["secteur"])
    if filtres.get("lieu"):
        # La ville du membre, ou celle de son poste actuel.
        postes_ici = Experience.objects.filter(
            membre=OuterRef("pk"), fin=None, lieu__unaccent__icontains=filtres["lieu"]
        )
        membres = membres.filter(
            Q(localisation__unaccent__icontains=filtres["lieu"]) | Exists(postes_ici)
        )
    if filtres.get("recherche"):
        membres = membres.filter(recherche_opportunite=True)
    return membres


def trier(membres, tri):
    """Par nom (par défaut), par promo la plus récente ou par date d'inscription."""
    if tri == "promo":
        # Un membre sans promo connue passe après les autres.
        return membres.annotate(derniere_promo=Max("formations__promo")).order_by(
            F("derniere_promo").desc(nulls_last=True), "nom", "prenom", "pk"
        )
    if tri == "recents":
        return membres.order_by("-cree_le", "-pk")
    return membres


def raccourcis(membre):
    """
    « Je cherche… » : des recherches toutes faites à partir du profil du membre connecté. Un
    raccourci n'apparaît que si le profil a de quoi le remplir.
    """
    liens = []
    formation = (
        membre.formations.exclude(promo=None).select_related("diplome").order_by("-promo").first()
    )
    if formation:
        liens.append(
            (
                f"Ma promo ({formation.diplome} {formation.promo})",
                {"diplome": formation.diplome_id, "promo": formation.promo},
            )
        )
    if membre.localisation:
        liens.append((f"Près de moi ({membre.localisation})", {"lieu": membre.localisation}))
    if membre.secteur_id:
        liens.append((f"Mon secteur ({membre.secteur})", {"secteur": membre.secteur_id}))
    liens.append(("En recherche d'opportunité", {"recherche": "on"}))
    liens.append(("Les derniers inscrits", {"tri": "recents"}))
    return [(libelle, urlencode(parametres)) for libelle, parametres in liens]


@require_GET
@reserve_aux_membres_valides
def annuaire(request):
    formulaire = FiltresAnnuaire(request.GET)
    # Une valeur invalide (promo=abc…) est ignorée : on garde seulement les filtres valides.
    formulaire.is_valid()
    membres = filtrer(membres_de_l_annuaire(), formulaire.cleaned_data)
    membres = trier(membres, formulaire.cleaned_data.get("tri"))
    # Les formations et les postes des 25 membres de la page en deux requêtes, pas une par membre.
    membres = membres.prefetch_related(formations_completes(), "experiences")
    page = Paginator(membres, MEMBRES_PAR_PAGE).get_page(request.GET.get("page"))

    # Les liens « Page suivante » gardent la recherche et les filtres : ?q=…&promo=…&page=
    parametres = request.GET.copy()
    parametres.pop("page", None)
    lien_page = f"?{parametres.urlencode()}&page=" if parametres else "?page="
    contexte = {
        "formulaire": formulaire,
        "page": page,
        "lien_page": lien_page,
        "raccourcis": raccourcis(request.user),
    }

    # HTMX ne redemande que la liste ; un retour arrière du navigateur redemande la page entière.
    partiel = (
        "HX-Request" in request.headers and "HX-History-Restore-Request" not in request.headers
    )
    gabarit = "membres/_resultats.html" if partiel else "membres/annuaire.html"
    reponse = render(request, gabarit, contexte)
    # La même adresse renvoie la page entière ou la liste seule : le cache doit les distinguer.
    patch_vary_headers(reponse, ["HX-Request"])
    return reponse


@require_GET
@reserve_aux_membres_valides
def fiche(request, pk):
    """
    La fiche d'un membre de l'annuaire. Un membre masqué, en attente, refusé ou inactif
    donne une 404, comme s'il n'existait pas. Seule exception : chacun voit sa propre fiche,
    même masquée, pour savoir ce que les autres verront.
    """
    if pk == request.user.pk:
        membres = Membre.objects.all()
    else:
        membres = membres_de_l_annuaire()
    membre = get_object_or_404(
        membres.select_related("secteur").prefetch_related(formations_completes(), "experiences"),
        pk=pk,
    )
    contexte = {"membre": membre, "coups_de_main": nb_coups_de_main(membre)}
    return render(request, "membres/fiche.html", contexte)


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_connectes  # ouvert aussi en attente de validation (décision 0005)
def parametres(request):
    """
    Le membre règle ses propres paramètres. Pas d'identifiant dans l'adresse : on modifie
    toujours le compte connecté (request.user), jamais celui d'un autre.
    """
    # Une case décochée n'est pas envoyée : le formulaire doit être lié dès qu'il y a un POST.
    donnees = request.POST if request.method == "POST" else None
    formulaire = ParametresForm(donnees, instance=request.user)
    if formulaire.is_bound and formulaire.is_valid():
        formulaire.save()
        messages.success(request, "Vos paramètres sont enregistrés.")
        # Redirection après l'envoi : recharger la page ne renvoie pas le formulaire.
        return redirect("membres:parametres")
    return render(request, "membres/parametres.html", {"formulaire": formulaire})


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_connectes  # ouvert aussi en attente de validation (décision 0005)
def profil(request):
    """
    Le membre complète sa situation et son parcours (#59). Comme Paramètres : toujours son
    propre compte. Les deux formulaires s'enregistrent ensemble, ou pas du tout.
    """
    donnees = request.POST if request.method == "POST" else None
    situation = SituationForm(donnees, instance=request.user, prefix="situation")
    parcours = ParcoursFormSet(donnees, instance=request.user, prefix="parcours")
    if parcours.is_bound and situation.is_valid() and parcours.is_valid():
        situation.save()
        parcours.save()
        messages.success(request, "Votre profil est enregistré.")
        return redirect("membres:profil")
    contexte = {
        "situation": situation,
        "parcours": parcours,
        "completude": completude(request.user),
    }
    return render(request, "membres/profil.html", contexte)


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_connectes  # comme Paramètres : toujours son propre compte
def photo(request):
    """
    Le membre choisit sa photo : un fichier de son poste, ou une prise de vue de sa webcam
    (static/js/photo-webcam.js, qui dépose l'image dans le même champ de fichier).
    « Retirer ma photo » fait revenir les initiales.
    """
    membre = request.user
    ancienne = membre.photo.name
    if request.method == "POST" and "retirer" in request.POST:
        membre.photo.delete(save=True)
        messages.success(request, "Votre photo est retirée.")
        return redirect("membres:photo")
    formulaire = PhotoForm(request.POST or None, request.FILES or None, instance=membre)
    if request.method == "POST" and formulaire.is_valid():
        formulaire.save()
        if ancienne:
            # L'ancienne photo ne reste pas sur le serveur.
            membre.photo.storage.delete(ancienne)
        messages.success(request, "Votre photo est enregistrée.")
        return redirect("membres:photo")
    # Un formulaire refusé a déjà posé le fichier refusé sur le compte en mémoire.
    membre.photo.name = ancienne
    return render(request, "membres/photo.html", {"formulaire": formulaire})
