from pathlib import PurePath
from uuid import uuid4

from django.core.files.storage import default_storage
from django.shortcuts import render

from membres.droits import reserve_aux_membres_valides

from .formulaires import EnvoiImageForm

DOSSIER = "articles/texte"


@reserve_aux_membres_valides
def envoyer(request):
    """
    La petite fenêtre que l'éditeur ouvre avec « Parcourir… » : le membre y choisit une image
    de son poste. Une fois l'image enregistrée, la page rend la main à l'éditeur, qui la
    place dans le texte (static/js/image-envoyee.js).
    """
    formulaire = EnvoiImageForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and formulaire.is_valid():
        image = formulaire.cleaned_data["image"]
        # Un nom au hasard : deux « photo.jpg » ne s'écrasent pas, et le nom d'origine,
        # qui peut contenir un nom de personne, ne se retrouve pas dans l'adresse.
        extension = PurePath(image.name).suffix.lower()
        chemin = default_storage.save(f"{DOSSIER}/{uuid4().hex}{extension}", image)
        return render(
            request,
            "images/envoyee.html",
            {
                "adresse": default_storage.url(chemin),
                "texte_alternatif": formulaire.cleaned_data["texte_alternatif"],
                "legende": formulaire.cleaned_data["legende"],
                # Le numéro que l'éditeur a mis dans l'adresse pour reconnaître la réponse.
                "numero": request.GET.get("CKEditorFuncNum", ""),
            },
        )
    return render(request, "images/envoyer.html", {"formulaire": formulaire})
