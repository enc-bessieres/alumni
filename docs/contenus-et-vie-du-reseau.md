# Contenus et vie du réseau

Domaine de Marie-Dominique : pages libres, accueil, blog, fil d'actualité, commentaires et images envoyées par les membres. Cette page explique ce qui existe, comment s'en servir et comment le vérifier.

## Ce qui est livré

| Élément | Où | Rôle |
|---|---|---|
| **Pages libres** | `pages_libres/` | Pages modifiables dans le back-office, à l'adresse `/page/<adresse>/`. Cinq pages créées au départ (migration 0002) : À propos, Mentions légales, CGU, Politique de confidentialité, Charte du mentorat |
| **Éditeur de texte** | `texte_riche/champs.py` | Le champ `ChampTexteRiche` et la fonction `nettoyer()` : titres h2 et h3, gras, italique, listes, citations, liens. Tout le reste est retiré à l'enregistrement (fiche 0002) |
| **Accueil** | `accueil/views.py`, `templates/accueil/index.html` | Bandeau (avec « Rejoindre le réseau » pour un visiteur), trois derniers articles, le réseau en chiffres, derniers inscrits et encart mentorat (ces deux derniers pour les membres validés) |
| **Blog** | `blog/` | Liste des articles publiés, page d'un article, écriture d'un article par un membre validé (publié tout de suite), image avec texte alternatif (ajoutée dans le back-office ou par la commande des anciens articles) |
| **Vues et « j'aime »** | `blog/views.py`, modèle `Jaime` | Une vue est comptée une fois par session ; un membre validé aime ou n'aime plus un article |
| **Commentaires d'articles** | `blog/` (#131) | Un membre validé commente, modifie et supprime ses propres commentaires |
| **Signalement d'un article** | `blog/`, modèle `Signalement` | Un membre validé signale un article à l'équipe, avec un motif facultatif |
| **Fil d'actualité** | `fil/` | Posts des membres, articles, événements et offres d'emploi publiés, du plus récent au plus ancien, 20 par page. Réservé aux membres validés |
| **Posts et leurs commentaires** | `fil/` (#146) | Un membre écrit, modifie et supprime ses posts et ses commentaires |
| **Liste noire** | `moderation/` | Les formulaires d'articles, de posts et de commentaires refusent un mot interdit, sans tenir compte des majuscules ni des accents. La liste se modifie dans le back-office |
| **Retrait dans le back-office** | `blog/admin.py`, `fil/admin.py` | Actions « Retirer les … sélectionnés » sur les articles, les posts et les commentaires, et « Retirer les articles signalés » dans les signalements. Un contenu retiré est caché, pas supprimé (fiche 0008) |
| **Images envoyées** | `images/outils.py` | `verifier_taille()` refuse une image de plus de 5 Mo ; `nettoyer_image()` retire les métadonnées (EXIF) et réduit la largeur à 1600 px (fiche 0007) |
| **Reprise des anciens articles** | `blog/management/commands/importer_anciens_articles.py` (#175) | Crée les anciens articles du blog de Datalumni (15 au 15 décembre 2026) à partir d'un fichier JSON, avec leur adresse et leur date d'origine |

## S'en servir

**Modifier une page libre** : back-office › Pages libres › la page. Le contenu passe par `nettoyer()` à l'enregistrement, même s'il est saisi ailleurs que dans l'éditeur.

**Retirer un contenu** : back-office › Blog (ou Fil) › cocher le contenu › action « Retirer les … sélectionnés ». Pour un article signalé : back-office › Blog › Signalements, puis les actions « Retirer les articles signalés » et « Marquer comme traités ».

**Reprendre les anciens articles** :

```bash
docker compose exec web python manage.py importer_anciens_articles sources/anciens-articles/articles.json
```

- Le fichier est une liste d'articles. Champs obligatoires : `adresse`, `titre`, `contenu` (HTML), `publie_le` (AAAA-MM-JJ). Champs facultatifs : `resume`, `image` (chemin depuis le dossier du fichier JSON, par exemple `images/nom-de-l-article.jpg`) et `texte_alternatif`, obligatoire dès qu'il y a une image.
- **Tout est vérifié avant d'écrire** : un champ manquant, une date mal écrite, une image introuvable ou de plus de 5 Mo, une image sans texte alternatif, un texte trop long, une adresse avec espace ou accent, ou une adresse en double arrêtent la commande. Aucun article n'est alors créé.
- **Rejouable** : un article est retrouvé par son adresse. Relancer la commande met les articles à jour, sans doublon. **À ne plus relancer une fois le site ouvert** : une relance remet chaque article comme dans le fichier (un article retiré par l'équipe serait republié, une correction faite dans le back-office serait écrasée).
- **Ajouter un article publié depuis** :
    1. Enregistrer son image (en JPG, nommée comme l'adresse de l'article) dans `sources/anciens-articles/images/`.
    2. Dans le navigateur, sur l'article : F12, clic droit sur le bloc qui contient tout le texte, Copy › Copy outerHTML, et coller tel quel dans `sources/anciens-articles/contenu.html`.
    3. Ajouter l'article à la fin de `articles.json` (adresse, titre, date, image, texte alternatif), avec un contenu vide.
    4. Mettre le contenu en place : les `<br>` deviennent des paragraphes, et le module `json` protège les guillemets.

       ```bash
       docker compose exec -T web python -c "import json, re; f = 'sources/anciens-articles/articles.json'; a = json.load(open(f, encoding='utf-8')); t = open('sources/anciens-articles/contenu.html', encoding='utf-8').read(); t = re.sub(r'<br\s*/?>', '</p><p>', t); a[-1]['contenu'] = ' '.join(t.split()); open(f, 'w', encoding='utf-8').write(json.dumps(a, ensure_ascii=False, indent=2) + '\n')"
       ```

    5. Relancer la commande, puis ouvrir l'article : pas de titre en double, pas de `\` dans le texte, et aucun lien vers un profil ou une page de l'ancien site (à retirer en gardant le texte).
- **Les vrais fichiers ne vont jamais dans ce dépôt** : ils contiennent de vraies personnes (noms, photos). Le dossier `sources/anciens-articles/` est dans le `.gitignore`, et les fichiers sont rangés dans le dépôt privé `alumni-donnees` (décision de M. Robert, fiche 0006).

## Vérifier en 5 minutes

```bash
docker compose exec web python manage.py test accueil blog fil pages_libres images texte_riche moderation
docker compose exec web python manage.py charger_donnees_dev
```

| Vérification | Résultat attendu |
|---|---|
| Les tests | `OK` |
| http://localhost:8000/ sans être connecté | Le bandeau avec « Rejoindre le réseau », les derniers articles et les chiffres ; ni « Derniers inscrits » ni « Mentorat » |
| La même page connecté avec un faux membre | « Derniers inscrits » et l'encart « Mentorat » en plus |
| http://localhost:8000/blog/ › « Écrire un article » | L'article est publié tout de suite et apparaît en haut de la liste |
| Écrire un commentaire avec un mot de la liste noire | Le commentaire est refusé, le mot est cité |
| Aimer un article, puis cliquer à nouveau | Le compteur gagne 1, puis revient à sa valeur : un second clic retire le « j'aime » |
| http://localhost:8000/fil/ | Posts, articles, événements et offres mélangés, du plus récent au plus ancien |
| Back-office › Fil › Posts › « Retirer les posts sélectionnés » | Le post disparaît du fil, mais reste dans le back-office |
| http://localhost:8000/page/cgu/ | La page s'affiche ; un lien vers `/page/inconnue/` donne une erreur 404 |

## Choix à connaître

- **Tout contenu riche passe par `nettoyer()`**, y compris dans le back-office et dans la commande des anciens articles. Pas de `<br>` ni d'images dans le texte : l'image d'un article est un champ à part, avec son texte alternatif.
- **Modération après publication** (fiche 0008) : pas de validation avant publication, mais une liste noire, le signalement et le retrait. Un contenu retiré est caché (`retire=True`, ou statut « Refusé » pour un article) pour que l'équipe garde la trace.
- **Un membre ne modifie et ne supprime que ses propres contenus** : les vues cherchent le contenu avec `auteur=request.user`. Un autre membre obtient une erreur 404.
- **Les migrations de données sont figées** : la migration 0003 des pages libres recopie la liste de l'éditeur au lieu de l'importer, pour donner toujours le même résultat, même si la liste change plus tard.
- **Les vues d'un article** sont comptées avec `F("vues") + 1`, pour que deux visites en même temps ne se perdent pas.
- **Les règles de visibilité viennent des autres domaines** : le fil reprend `offres_publiees()` (offres), l'accueil reprend `membres_de_l_annuaire()` (comptes) et `mentors_visibles()` (mentorat). Si une règle change chez eux, l'accueil et le fil suivent sans modification.

## Ce qui reste

- **Pagination du blog** (#166) : prête sur sa branche, avec ses tests. #182 est fusionnée, la PR peut donc partir si M. Robert est d'accord.
- **Texte des CGU et de la politique de confidentialité** : texte de M. Chenut corrigé avec l'équipe, en attente des dernières réponses avant la PR (migration 0004 des pages libres).
- **Textes d'À propos, des mentions légales et de la charte du mentorat** (#190) : à fournir par l'ENC. Les mentions légales sont obligatoires avant la mise en ligne.
- **Image dans le formulaire « Écrire un article »** (#191) : pour l'instant, seul le back-office permet d'ajouter une image à un article.
- **Auteur des articles** (#199) : « Par Prénom Nom » pour les membres connectés, « Par l'ENC Bessières » pour un article sans auteur.
- **Articles publiés sur Datalumni avant la bascule** : la veille, vérifier le blog de l'ancien site et ajouter les nouveaux articles (procédure de bascule, § 1). Le fichier en compte 15 au 15 décembre 2026.
- **Signalement des commentaires** (#150) : un seul mécanisme pour les commentaires d'articles et de posts, à décider avec M. Robert.
- **Présentation du fil** (#168) : étiquettes et cartes, après les composants partagés de Steeve.
- **Confirmation avant suppression** (#173) : une petite fenêtre de confirmation avant de supprimer un post ou un commentaire.
- **Date des offres dans le fil** : le fil les classe par date de création ; une date de publication dépend du modèle des offres (Vera).
