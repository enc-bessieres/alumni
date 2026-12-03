from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from blog.models import Article
from evenements.models import Evenement
from membres.droits import reserve_aux_membres_valides

from .forms import PostForm
from .models import Post


def elements_du_fil():
    """Posts, articles et événements publiés, mélangés du plus récent au plus ancien."""
    posts = Post.objects.filter(retire=False).select_related("auteur")
    articles = Article.objects.filter(statut=Article.Statut.PUBLIE)
    evenements = Evenement.objects.filter(publie=True)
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
    )
    return sorted(elements, key=lambda element: element["date"], reverse=True)


@reserve_aux_membres_valides
def fil(request):
    if request.method == "POST":
        formulaire = PostForm(request.POST)
        if formulaire.is_valid():
            post = formulaire.save(commit=False)
            post.auteur = request.user
            post.save()
            messages.success(request, "Votre post est publié.")
            return redirect("fil:fil")
    else:
        formulaire = PostForm()
    page = Paginator(elements_du_fil(), 20).get_page(request.GET.get("page"))
    return render(request, "fil/fil.html", {"formulaire": formulaire, "page": page})


@require_POST
@reserve_aux_membres_valides
def supprimer(request, pk):
    post = get_object_or_404(Post, pk=pk, auteur=request.user)
    post.delete()
    messages.success(request, "Votre post est supprimé.")
    return redirect("fil:fil")


@reserve_aux_membres_valides
def modifier(request, pk):
    post = get_object_or_404(Post, pk=pk, auteur=request.user, retire=False)
    if request.method == "POST":
        formulaire = PostForm(request.POST, instance=post)
        if formulaire.is_valid():
            formulaire.save()
            messages.success(request, "Votre post est modifié.")
            return redirect("fil:fil")
    else:
        formulaire = PostForm(instance=post)
    return render(request, "fil/modifier.html", {"formulaire": formulaire})
