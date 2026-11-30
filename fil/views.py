from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render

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
