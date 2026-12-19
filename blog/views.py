from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from membres.droits import est_membre_valide, reserve_aux_membres_valides

from .forms import ArticleForm, CommentaireForm, SignalementForm
from .models import Article, Commentaire, Jaime, Signalement


def detail(request, slug):
    article = get_object_or_404(Article, slug=slug, statut=Article.Statut.PUBLIE)
    deja_vus = request.session.get("articles_vus", [])
    if article.pk not in deja_vus:
        Article.objects.filter(pk=article.pk).update(vues=F("vues") + 1)
        article.vues += 1
        request.session["articles_vus"] = deja_vus + [article.pk]
    membre_valide = est_membre_valide(request.user)
    deja_aime = membre_valide and article.jaimes.filter(membre=request.user).exists()
    commentaires = article.commentaires.filter(retire=False).select_related("auteur")
    return render(
        request,
        "blog/detail.html",
        {
            "article": article,
            "nb_jaimes": article.jaimes.count(),
            "peut_aimer": membre_valide,
            "deja_aime": deja_aime,
            "peut_signaler": membre_valide,
            "nb_commentaires": commentaires.count(),
            "est_membre": membre_valide,
            # L'auteur n'est montré qu'aux membres validés, comme dans l'annuaire (règle 5).
            "voit_l_auteur": membre_valide,
            "est_l_auteur": membre_valide and article.auteur_id == request.user.pk,
            "commentaires": commentaires if membre_valide else None,
            "formulaire_commentaire": CommentaireForm() if membre_valide else None,
        },
    )


ARTICLES_PAR_PAGE = 20  # comme le fil


def liste(request):
    articles = Article.objects.filter(statut=Article.Statut.PUBLIE)
    page = Paginator(articles, ARTICLES_PAR_PAGE).get_page(request.GET.get("page"))
    contexte = {
        "articles": page.object_list,
        "page": page,
        "peut_ecrire": est_membre_valide(request.user),
    }
    return render(request, "blog/liste.html", contexte)


def article_de_l_auteur(request, slug):
    """
    L'article, seulement pour son auteur et tant qu'il est publié : un article retiré par
    l'équipe ne se modifie plus ni ne se supprime, pour garder la trace. Sinon 404.
    """
    return get_object_or_404(Article, slug=slug, auteur=request.user, statut=Article.Statut.PUBLIE)


@reserve_aux_membres_valides
def modifier(request, slug):
    """L'auteur corrige son article. L'adresse ne change pas : les liens partagés restent bons."""
    article = article_de_l_auteur(request, slug)
    if request.method == "POST":
        # Le même formulaire que « Écrire » : la liste noire et le nettoyage s'appliquent aussi.
        formulaire = ArticleForm(request.POST, request.FILES, instance=article)
        if formulaire.is_valid():
            article = formulaire.save(commit=False)
            article.modifie_le = timezone.now()
            article.save()
            messages.success(request, "Votre article est modifié.")
            return redirect(article)
    else:
        formulaire = ArticleForm(instance=article)
    return render(request, "blog/ecrire.html", {"formulaire": formulaire, "article": article})


@reserve_aux_membres_valides
def supprimer(request, slug):
    """L'auteur supprime son article, après une page de confirmation."""
    article = article_de_l_auteur(request, slug)
    if request.method == "POST":
        article.delete()
        messages.success(request, "Votre article est supprimé.")
        return redirect("blog:liste")
    return render(request, "blog/supprimer.html", {"article": article})


def adresse_unique(titre):
    """Calcule une adresse à partir du titre, en ajoutant -2, -3… si elle est déjà prise."""
    base = slugify(titre)[:40] or "article"
    adresse = base
    numero = 2
    while Article.objects.filter(slug=adresse).exists():
        adresse = f"{base}-{numero}"
        numero += 1
    return adresse


@reserve_aux_membres_valides
def ecrire(request):
    if request.method == "POST":
        formulaire = ArticleForm(request.POST, request.FILES)
        if formulaire.is_valid():
            article = formulaire.save(commit=False)
            article.auteur = request.user
            article.statut = Article.Statut.PUBLIE
            article.slug = adresse_unique(article.titre)
            article.save()
            messages.success(request, "Merci ! Votre article est publié.")
            return redirect(article)
    else:
        formulaire = ArticleForm()
    return render(request, "blog/ecrire.html", {"formulaire": formulaire})


@require_POST
@reserve_aux_membres_valides
def commenter(request, slug):
    article = get_object_or_404(Article, slug=slug, statut=Article.Statut.PUBLIE)
    formulaire = CommentaireForm(request.POST)
    if formulaire.is_valid():
        commentaire = formulaire.save(commit=False)
        commentaire.article = article
        commentaire.auteur = request.user
        commentaire.save()
        messages.success(request, "Votre commentaire est publié.")
    else:
        messages.error(request, formulaire.errors["texte"][0])
    return redirect(article)


@reserve_aux_membres_valides
def modifier_commentaire(request, pk):
    commentaire = get_object_or_404(Commentaire, pk=pk, auteur=request.user, retire=False)
    if request.method == "POST":
        formulaire = CommentaireForm(request.POST, instance=commentaire)
        if formulaire.is_valid():
            formulaire.save()
            messages.success(request, "Votre commentaire est modifié.")
            return redirect(commentaire.article)
    else:
        formulaire = CommentaireForm(instance=commentaire)
    return render(
        request,
        "blog/modifier_commentaire.html",
        {"formulaire": formulaire, "commentaire": commentaire},
    )


@require_POST
@reserve_aux_membres_valides
def supprimer_commentaire(request, pk):
    commentaire = get_object_or_404(Commentaire, pk=pk, auteur=request.user, retire=False)
    article = commentaire.article
    commentaire.delete()
    messages.success(request, "Votre commentaire est supprimé.")
    return redirect(article)


@require_POST
@reserve_aux_membres_valides
def signaler(request, slug):
    article = get_object_or_404(Article, slug=slug, statut=Article.Statut.PUBLIE)
    formulaire = SignalementForm(request.POST)
    if formulaire.is_valid():
        _, cree = Signalement.objects.get_or_create(
            article=article,
            membre=request.user,
            defaults={"motif": formulaire.cleaned_data["motif"]},
        )
        if cree:
            messages.success(request, "Merci, l'équipe va vérifier cet article.")
        else:
            messages.info(request, "Vous avez déjà signalé cet article.")
    else:
        messages.error(request, "Le motif ne doit pas dépasser 200 caractères.")
    return redirect(article)


@require_POST
@reserve_aux_membres_valides
def aimer(request, slug):
    article = get_object_or_404(Article, slug=slug, statut=Article.Statut.PUBLIE)
    jaime, cree = Jaime.objects.get_or_create(article=article, membre=request.user)
    if not cree:
        jaime.delete()
    return redirect(article)
