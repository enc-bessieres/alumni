from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from fil.forms import PostForm
from fil.views import posts_visibles
from membres.droits import reserve_aux_membres_valides
from notifications.models import notifier

from .forms import ClassesForm, GroupeForm
from .models import Adhesion, Depart, Groupe
from .promos import inscrire


def groupes_valides(membre):
    """Les groupes validés, avec leur nombre de membres, et si ce membre en fait partie."""
    return (
        Groupe.objects.filter(statut=Groupe.Statut.VALIDE)
        .annotate(
            nb_membres=Count("adhesions"),
            est_membre=Exists(Adhesion.objects.filter(groupe=OuterRef("pk"), membre=membre)),
        )
        # Les adhésions avec leur membre, en une requête : la pile d'avatars de chaque carte.
        .prefetch_related(Prefetch("adhesions", queryset=Adhesion.objects.select_related("membre")))
    )


@require_GET
@reserve_aux_membres_valides
def liste(request):
    """Tous les groupes, les miens d'abord. ?q= cherche dans le nom et la description."""
    # Le membre retrouve ses groupes de promo dès sa première visite, sans attendre la commande.
    inscrire([request.user.pk])
    groupes = groupes_valides(request.user)
    q = request.GET.get("q", "").strip()[:100]
    for mot in q.split():
        groupes = groupes.filter(
            Q(nom__unaccent__icontains=mot) | Q(description__unaccent__icontains=mot)
        )
    mes_groupes = request.GET.get("vue") == "mes-groupes"
    if mes_groupes:
        groupes = groupes.filter(est_membre=True)
    elif not q:
        # Des centaines de promos noieraient la liste : celles des autres se trouvent en cherchant.
        groupes = groupes.filter(Q(promo__isnull=True) | Q(est_membre=True))
    contexte = {
        "groupes": groupes.order_by("-est_membre", "-nb_membres", "nom"),
        "q": q,
        "mes_groupes": mes_groupes,
        # Le formulaire « Mes classes », pour qui enseigne.
        "classes": ClassesForm() if enseigne(request.user) else None,
        # Ses propres groupes pas encore validés : le créateur voit où en est sa demande.
        "en_attente": Groupe.objects.filter(createur=request.user, statut=Groupe.Statut.EN_ATTENTE),
    }
    return render(request, "groupes/liste.html", contexte)


def enseigne(membre):
    """Enseignants et équipe administrative : ils choisissent les promos qu'ils ont suivies."""
    return membre.categorie in (membre.Categorie.ENSEIGNANT, membre.Categorie.ADMINISTRATIF)


@require_POST
@reserve_aux_membres_valides
def mes_classes(request):
    """Un enseignant rejoint d'un coup les promos d'un diplôme, d'une année à une autre.

    Seules les promos qui existent déjà (celles qui ont des membres) sont rejointes ; il peut
    ensuite quitter une promo comme n'importe quel groupe.
    """
    if not enseigne(request.user):
        raise PermissionDenied
    formulaire = ClassesForm(request.POST)
    if not formulaire.is_valid():
        for erreurs in formulaire.errors.values():
            messages.error(request, " ".join(erreurs))
        return redirect("groupes:liste")
    debut = formulaire.cleaned_data["debut"]
    fin = formulaire.cleaned_data["fin"] or debut
    promos = Groupe.objects.filter(
        statut=Groupe.Statut.VALIDE,
        diplome=formulaire.cleaned_data["diplome"],
        promo__range=(debut, fin),
    )
    nouvelles = 0
    for groupe in promos:
        nouvelles += Adhesion.objects.get_or_create(groupe=groupe, membre=request.user)[1]
    Depart.objects.filter(groupe__in=promos, membre=request.user).delete()
    if nouvelles:
        pluriel = "s" if nouvelles > 1 else ""
        messages.success(request, f"Vous avez rejoint {nouvelles} promo{pluriel}.")
    elif promos:
        messages.info(request, "Vous étiez déjà dans ces promos.")
    else:
        messages.info(request, "Aucune promo de ce diplôme n'existe encore pour ces années.")
    return redirect(f"{reverse('groupes:liste')}?vue=mes-groupes")


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def creer(request):
    """Un membre validé propose un groupe : il n'apparaît qu'après validation par l'école."""
    formulaire = GroupeForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        groupe = formulaire.save(commit=False)
        groupe.createur = request.user
        groupe.save()
        Adhesion.objects.create(groupe=groupe, membre=request.user, animateur=True)
        messages.success(request, "Merci ! Votre groupe sera visible après validation par l'école.")
        return redirect("groupes:liste")
    return render(request, "groupes/creer.html", {"formulaire": formulaire})


@require_GET
@reserve_aux_membres_valides
def detail(request, slug):
    groupe = get_object_or_404(groupes_valides(request.user), slug=slug)
    contexte = {"groupe": groupe, "adhesions": groupe.adhesions.all()}
    # Les posts ne sont lus que par les membres du groupe.
    if groupe.est_membre:
        contexte["posts"] = posts_visibles(request.user).filter(groupe=groupe)
        contexte["formulaire"] = PostForm()
    return render(request, "groupes/detail.html", contexte)


@require_POST
@reserve_aux_membres_valides
def rejoindre(request, slug):
    groupe = get_object_or_404(groupes_valides(request.user), slug=slug)
    _, cree = Adhesion.objects.get_or_create(groupe=groupe, membre=request.user)
    Depart.objects.filter(groupe=groupe, membre=request.user).delete()
    if cree:
        messages.success(request, f"Bienvenue dans le groupe « {groupe.nom} » !")
        for adhesion in groupe.adhesions.filter(animateur=True).exclude(membre=request.user):
            notifier(
                adhesion.membre,
                f"{request.user.prenom} {request.user.nom} a rejoint votre groupe "
                f"« {groupe.nom} ».",
                groupe.get_absolute_url(),
            )
    return redirect(groupe)


@require_POST
@reserve_aux_membres_valides
def quitter(request, slug):
    groupe = get_object_or_404(groupes_valides(request.user), slug=slug)
    if Adhesion.objects.filter(groupe=groupe, membre=request.user).delete()[0]:
        if groupe.promo:
            Depart.objects.get_or_create(groupe=groupe, membre=request.user)
        messages.success(request, f"Vous avez quitté le groupe « {groupe.nom} ».")
    return redirect(groupe)


@require_POST
@reserve_aux_membres_valides
def publier(request, slug):
    """Un membre du groupe y publie un post. Les autres reçoivent une page 404."""
    groupe = get_object_or_404(groupes_valides(request.user).filter(est_membre=True), slug=slug)
    formulaire = PostForm(request.POST)
    if formulaire.is_valid():
        post = formulaire.save(commit=False)
        post.auteur = request.user
        post.groupe = groupe
        post.save()
        messages.success(request, "Votre post est publié dans le groupe.")
    else:
        messages.error(request, formulaire.errors["texte"][0])
    return redirect(groupe)
