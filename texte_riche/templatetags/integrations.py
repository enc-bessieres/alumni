"""
Transforme, à l'affichage, un lien seul sur sa ligne :
- vers une vidéo YouTube, en lecteur vidéo ;
- vers une publication de LinkedIn, Instagram, TikTok, Facebook ou X (ex-Twitter), en encadré
  aux couleurs du site qui mène à la publication.

Le texte enregistré ne change pas : il ne contient qu'un lien, que nh3 a déjà nettoyé.
Un lien placé au milieu d'une phrase reste un lien.
"""

import re
from html import unescape

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


def seul_sur_sa_ligne(adresse):
    """Un paragraphe qui ne contient que cette adresse, écrite telle quelle ou en lien."""
    return re.compile(rf'<p>\s*(?:<a [^>]*href=")?{adresse}(?:"[^>]*>[^<]*</a>)?\s*</p>')


# Les trois formes d'adresse d'une vidéo ; son identifiant fait toujours 11 caractères.
YOUTUBE = (
    r"https://(?:(?:www\.|m\.)?youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)"
    r"(?P<video>[\w-]{11})[^\s\"<]*"
)
# Les réseaux reconnus : le nom de domaine, puis le nom affiché dans l'encadré.
RESEAUX = {
    "facebook.com": "Facebook",
    "fb.watch": "Facebook",
    "instagram.com": "Instagram",
    "linkedin.com": "LinkedIn",
    "tiktok.com": "TikTok",
    "twitter.com": "X",
    "x.com": "X",
}
RESEAU = (
    r"(?P<adresse>https://(?:[\w-]+\.)*(?P<domaine>"
    + "|".join(re.escape(domaine) for domaine in RESEAUX)
    + r")/[^\s\"<]+)"
)

LIEN_YOUTUBE = seul_sur_sa_ligne(YOUTUBE)
LIEN_RESEAU = seul_sur_sa_ligne(RESEAU)


def lecteur_youtube(trouve):
    # youtube-nocookie.com : le lecteur de YouTube qui ne dépose pas de cookie avant la lecture.
    # referrerpolicy : YouTube refuse de lire une vidéo si le site ne dit pas d'où il l'appelle.
    return format_html(
        '<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{}"'
        ' title="Vidéo YouTube" loading="lazy" allowfullscreen'
        ' referrerpolicy="strict-origin-when-cross-origin"'
        ' allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; web-share">'
        "</iframe></div>",
        trouve["video"],
    )


def encadre_reseau(trouve):
    reseau = RESEAUX[trouve["domaine"]]
    # L'adresse sort d'un texte HTML (« &amp; ») : on la remet en clair, format_html la protège.
    return format_html(
        '<p class="publication publication--{}"><a href="{}" rel="noopener">'
        "Voir la publication sur {}</a></p>",
        reseau.lower(),
        unescape(trouve["adresse"]),
        reseau,
    )


@register.filter
def avec_integrations(html):
    """À placer à la place de |safe sur un texte riche déjà nettoyé."""
    html = LIEN_YOUTUBE.sub(lecteur_youtube, html or "")
    html = LIEN_RESEAU.sub(encadre_reseau, html)
    return mark_safe(html)  # noqa: S308 — le texte vient de ChampTexteRiche, nettoyé par nh3
