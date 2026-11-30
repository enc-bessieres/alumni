from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from membres.droits import reserve_aux_membres_valides

from .forms import PostForm
from .models import Post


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
    posts = Post.objects.filter(retire=False).select_related("auteur")
    page = Paginator(posts, 20).get_page(request.GET.get("page"))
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
