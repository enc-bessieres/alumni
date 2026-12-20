from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from blog.models import Article
from blog.models import Commentaire as CommentaireDArticle
from entraide.models import Demande
from evenements.models import Evenement
from groupes.models import Groupe
from membres.droits import reserve_aux_membres_valides
from notifications.models import notifier
from offres.views import offres_publiees

from .forms import CommentaireForm, PostForm, PublierForm
from .models import Choix, Commentaire, Jaime, Post, Signalement
from .sondages import sondage
from .sondages import voter as enregistrer_le_vote


def posts_lisibles(membre=None):
    """
    Les posts que ce membre a le droit de lire : ceux du fil, et ceux de ses groupes.
    Toute vue qui ouvre un post par son numéro part d'ici, jamais de Post.objects.
    """
    du_fil = Q(groupe__isnull=True)
    if membre is None:
        return Post.objects.filter(du_fil, retire=False)
    # Une sous-requête et non une jointure : la jointure multiplierait les comptes plus bas.
    de_ses_groupes = Q(groupe__in=Groupe.objects.filter(adhesions__membre=membre))
    return Post.objects.filter(du_fil | de_ses_groupes, retire=False)


def posts_visibles(membre=None):
    """
    Les posts lisibles, avec leurs nombres de commentaires et de J'aime en une seule requête.
    distinct : sans lui, les deux jointures multiplieraient les comptes l'un par l'autre.
    Avec un membre, deja_aime dit s'il a aimé chaque post.
    """
    posts = (
        posts_lisibles(membre)
        .select_related("auteur", "groupe")
        .prefetch_related("choix")
        .annotate(
            nb_commentaires=Count(
                "commentaires", filter=Q(commentaires__retire=False), distinct=True
            ),
            nb_jaimes=Count("jaimes", distinct=True),
        )
    )
    if membre is not None:
        posts = posts.annotate(
            deja_aime=Exists(Jaime.objects.filter(post=OuterRef("pk"), membre=membre))
        )
    return posts


def elements_du_fil(membre=None):
    """Posts, articles, événements et offres publiés, mélangés du plus récent au plus ancien."""
    posts = posts_visibles(membre)
    articles = Article.objects.filter(statut=Article.Statut.PUBLIE)
    evenements = Evenement.objects.filter(publie=True)
    offres = offres_publiees()
    demandes = Demande.objects.filter(retire=False, reglee=False).select_related("auteur", "sorte")
    elements = (
        [{"type": "post", "date": post.cree_le, "objet": post} for post in posts]
        + [
            {"type": "article", "date": article.publie_le or article.cree_le, "objet": article}
            for article in articles
        ]
        + [
            {"type": "evenement", "date": evenement.cree_le, "objet": evenement}
            for evenement in evenements
        ]
        + [{"type": "offre", "date": offre.creee_le, "objet": offre} for offre in offres]
        + [{"type": "demande", "date": demande.cree_le, "objet": demande} for demande in demandes]
    )
    return sorted(elements, key=lambda element: element["date"], reverse=True)


@reserve_aux_membres_valides
def fil(request):
    if request.method == "POST":
        formulaire = PublierForm(request.POST)
        if formulaire.is_valid():
            formulaire.publier(request.user)
            messages.success(request, "Votre post est publié.")
            return redirect("fil:fil")
    else:
        formulaire = PublierForm()
    page = Paginator(elements_du_fil(request.user), 20).get_page(request.GET.get("page"))
    return render(request, "fil/fil.html", {"formulaire": formulaire, "page": page})


@reserve_aux_membres_valides
def detail(request, pk):
    post = get_object_or_404(posts_visibles(request.user), pk=pk)
    commentaires = post.commentaires.filter(retire=False).select_related("auteur")
    return render(
        request,
        "fil/detail.html",
        {"post": post, "commentaires": commentaires, "formulaire": CommentaireForm()},
    )


@require_POST
@reserve_aux_membres_valides
def aimer(request, pk):
    """Un clic ajoute le J'aime, un deuxième l'enlève. HTMX ne reçoit que le bouton."""
    post = get_object_or_404(posts_lisibles(request.user), pk=pk)
    jaime, cree = Jaime.objects.get_or_create(post=post, membre=request.user)
    if not cree:
        jaime.delete()
    elif post.auteur_id and post.auteur_id != request.user.pk:
        notifier(
            post.auteur,
            f"{request.user.prenom} {request.user.nom} aime votre post.",
            reverse("fil:detail", args=[post.pk]),
        )
    if "HX-Request" in request.headers:
        post.nb_jaimes = post.jaimes.count()
        post.deja_aime = cree
        return render(request, "fil/_jaime.html", {"post": post})
    return redirect("fil:detail", pk=post.pk)


@require_POST
@reserve_aux_membres_valides
def voter(request, pk):
    """Vote à un sondage, ou change son vote. HTMX ne reçoit que le sondage."""
    post = get_object_or_404(posts_lisibles(request.user), pk=pk)
    choix = get_object_or_404(Choix, post=post, pk=request.POST.get("choix") or 0)
    enregistrer_le_vote(post, request.user, choix)
    if "HX-Request" in request.headers:
        return render(request, "fil/_sondage.html", {"sondage": sondage(post, request.user)})
    return redirect("fil:detail", pk=post.pk)


@require_POST
@reserve_aux_membres_valides
def supprimer(request, pk):
    post = get_object_or_404(Post, pk=pk, auteur=request.user, retire=False)
    groupe = post.groupe
    post.delete()
    messages.success(request, "Votre post est supprimé.")
    return redirect(groupe or "fil:fil")


@reserve_aux_membres_valides
def modifier(request, pk):
    post = get_object_or_404(Post, pk=pk, auteur=request.user, retire=False)
    if request.method == "POST":
        formulaire = PostForm(request.POST, instance=post)
        if formulaire.is_valid():
            formulaire.save()
            messages.success(request, "Votre post est modifié.")
            return redirect(post.groupe or "fil:fil")
    else:
        formulaire = PostForm(instance=post)
    return render(request, "fil/modifier.html", {"formulaire": formulaire})


@require_POST
@reserve_aux_membres_valides
def commenter(request, pk):
    post = get_object_or_404(posts_lisibles(request.user), pk=pk)
    formulaire = CommentaireForm(request.POST)
    if formulaire.is_valid():
        commentaire = formulaire.save(commit=False)
        commentaire.post = post
        commentaire.auteur = request.user
        commentaire.save()
        messages.success(request, "Votre commentaire est publié.")
    else:
        messages.error(request, formulaire.errors["texte"][0])
    return redirect("fil:detail", pk=post.pk)


@reserve_aux_membres_valides
def modifier_commentaire(request, pk):
    commentaire = get_object_or_404(Commentaire, pk=pk, auteur=request.user, retire=False)
    if request.method == "POST":
        formulaire = CommentaireForm(request.POST, instance=commentaire)
        if formulaire.is_valid():
            formulaire.save()
            messages.success(request, "Votre commentaire est modifié.")
            return redirect("fil:detail", pk=commentaire.post.pk)
    else:
        formulaire = CommentaireForm(instance=commentaire)
    return render(
        request,
        "fil/modifier_commentaire.html",
        {"formulaire": formulaire, "commentaire": commentaire},
    )


@require_POST
@reserve_aux_membres_valides
def supprimer_commentaire(request, pk):
    commentaire = get_object_or_404(Commentaire, pk=pk, auteur=request.user, retire=False)
    post_pk = commentaire.post.pk
    commentaire.delete()
    messages.success(request, "Votre commentaire est supprimé.")
    return redirect("fil:detail", pk=post_pk)


# Ce qu'on peut signaler : le champ du signalement, les contenus visibles, la page où revenir.
SIGNALABLES = {
    "post": (
        "post",
        lambda membre: posts_lisibles(membre),
        lambda post: reverse("fil:detail", args=[post.pk]),
    ),
    "commentaire": (
        "commentaire",
        lambda membre: Commentaire.objects.filter(retire=False, post__in=posts_lisibles(membre)),
        lambda commentaire: reverse("fil:detail", args=[commentaire.post_id]),
    ),
    "commentaire-article": (
        "commentaire_article",
        lambda membre: CommentaireDArticle.objects.filter(
            retire=False, article__statut=Article.Statut.PUBLIE
        ),
        lambda commentaire: commentaire.article.get_absolute_url(),
    ),
}


@require_POST
@reserve_aux_membres_valides
def signaler(request, sorte, pk):
    """Un membre validé signale un post ou un commentaire à l'équipe, une seule fois."""
    if sorte not in SIGNALABLES:
        raise Http404
    champ, contenus, page = SIGNALABLES[sorte]
    cible = get_object_or_404(contenus(request.user), pk=pk)
    _, cree = Signalement.objects.get_or_create(
        membre=request.user,
        **{champ: cible},
        # Le motif est facultatif ; un motif trop long est coupé plutôt que refusé.
        defaults={"motif": request.POST.get("motif", "").strip()[:200]},
    )
    if cree:
        messages.success(request, "Merci, l'équipe va vérifier ce contenu.")
    else:
        messages.info(request, "Vous avez déjà signalé ce contenu.")
    return redirect(page(cible))
