from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from membres.droits import est_membre_valide, reserve_aux_membres_valides

from .forms import ArticleForm, CommentaireForm
from .models import Article, Commentaire


def detail(request, slug):
    article = get_object_or_404(Article, slug=slug, statut=Article.Statut.PUBLIE)
    commentaires = article.commentaires.filter(retire=False).select_related("auteur")
    est_membre = est_membre_valide(request.user)
    return render(
        request,
        "blog/detail.html",
        {
            "article": article,
            "nb_commentaires": commentaires.count(),
            "est_membre": est_membre,
            "commentaires": commentaires if est_membre else None,
            "formulaire_commentaire": CommentaireForm() if est_membre else None,
        },
    )


def liste(request):
    articles = Article.objects.filter(statut=Article.Statut.PUBLIE)
    peut_ecrire = est_membre_valide(request.user)
    return render(request, "blog/liste.html", {"articles": articles, "peut_ecrire": peut_ecrire})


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
        formulaire = ArticleForm(request.POST)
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
    commentaire = get_object_or_404(Commentaire, pk=pk, auteur=request.user)
    article = commentaire.article
    commentaire.delete()
    messages.success(request, "Votre commentaire est supprimé.")
    return redirect(article)
