# Gabarit et design du site

Domaine de Steeve (issues #11 et #44). Cette page explique comment le site est mis en forme et comment s'en servir dans une nouvelle page, sans écrire de CSS dans son domaine.

## Les fichiers

| Fichier | Contenu |
|---|---|
| `templates/base.html` | Le gabarit de toutes les pages : en-tête (logo, menu, zone membre), contenu, pied de page, barre du bas sur téléphone |
| `gabarit/menu.py` | Les entrées du menu, dans l'ordre ; les 4 premières vont dans la barre du bas sur téléphone, les autres dans « Plus ». Une entrée peut avoir un libellé court pour la barre du bas |
| `gabarit/context_processors.py` | Ce que toutes les pages reçoivent : le menu, les initiales du membre, `membre_valide`, les liens du pied de page |
| `static/css/site.css` | Les couleurs et tailles (`:root`), la typographie, l'en-tête, les formulaires, les boutons, les composants partagés, l'accueil et la fiche d'un membre |
| `static/css/pages.css` | La mise en page de chaque rubrique, d'après la classe de `<main>` : `contenu--offres`, `contenu--fil`, `contenu--compte` (pages de connexion)… |
| `static/css/mentorat.css`, `messagerie.css`, `parametres.css` | Les pages du mentorat, de la messagerie et des paramètres, chargées par ces pages seulement |
| `static/images/logo-enc-bessieres.png` | Le logo de l'école |

## Les règles

- **Les couleurs ne s'écrivent que dans `:root`** (`site.css`), sous forme de variables : `var(--bordeaux)`, `var(--fond)`… Un test le vérifie (`gabarit/tests.py`, `CouleursTests`).
- **Mobile d'abord** (règle 8) : les styles de base sont ceux du téléphone ; la tablette (48rem) et l'ordinateur (64rem) sont dans les `@media` en fin de fichier.
- **Le focus clavier reste visible** : aucune règle ne retire le contour d'une case à cocher ou d'un bouton radio (#163, testé).
- **Les animations** respectent le réglage « réduire les animations » de l'appareil.
- **Un domaine ne réécrit pas le CSS d'un autre** : pour une page d'un autre domaine, on passe par `pages.css` et la classe de `<main>`, sans toucher à ses gabarits.

## Les composants partagés

À reprendre tels quels dans un gabarit, sans CSS à écrire. Un exemple est aussi dans le commentaire de chaque classe, dans `site.css`.

| Besoin | Code |
|---|---|
| Une carte (un post, un article…) | `<article class="carte">…</article>` |
| L'en-tête d'une carte : initiales, auteur et date, étiquette | `<header class="carte-entete">{% include "gabarit/_avatar.html" with membre=post.auteur %}<p><strong>Prénom Nom</strong> <small>date</small></p><span class="etiquette etiquette--post">Post</span></header>` |
| Le type d'un élément | `etiquette--post` (bordeaux), `etiquette--article` (orange), `etiquette--evenement` (bleu) |
| Les initiales d'un membre | `{% include "gabarit/_avatar.html" with membre=… %}`, avec `petit=True` pour un commentaire. La photo du profil s'y branchera (Alex) |
| Une zone repliée derrière un bouton | `<details class="depliant"><summary class="bouton">Écrire un post</summary>…</details>` |
| Un article sans image | `<div class="vignette vignette--par-defaut" aria-hidden="true"></div>` |
| Un bouton | `<a class="bouton">`, ou `class="bouton bouton--secondaire"` pour le second |
| Une liste vide | `<p class="liste-vide">Aucun … pour le moment.</p>` |

## Vérifier

```bash
docker compose exec web python manage.py test gabarit
```

Puis, avec les fausses données, ouvrir l'accueil, l'annuaire, une fiche, les offres et la connexion :
- sur ordinateur (1280 px) : le logo, le menu sur une ligne, le pied de page en colonnes ;
- sur téléphone (375 px, outils du navigateur) : le logo et le nom sur une ligne, la barre du bas, rien ne déborde ;
- au clavier (touche Tab) : chaque lien, bouton et case montre où l'on est.

## Ce qui reste à faire

- Les adresses des deux écoles dans le pied de page (`À COMPLÉTER`).
- La photo du profil dans `gabarit/_avatar.html`, quand Alex l'aura ajoutée.
- Confirmer les couleurs avec la charte graphique de l'école (relevées sur son site).
