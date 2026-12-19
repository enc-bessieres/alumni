# 0008 — Modération après publication

**Date :** lundi 14 décembre 2026
**Statut :** proposée (issue #43)

## Contexte

Les membres validés peuvent écrire des articles, publier des posts dans le fil et commenter les articles et les posts. Il faut choisir comment l'équipe de l'école garde la maîtrise de ce qui est publié.

La première version du blog envoyait chaque article écrit par un membre en validation : il restait invisible tant que l'équipe ne l'avait pas accepté dans le back-office. Le 23 novembre, avec M. Robert, nous avons supprimé cette étape : les articles des membres sont publiés directement (issue #43).

## Décision

La modération se fait **après** la publication, et non avant. Elle repose sur trois outils, communs aux articles, aux posts et aux commentaires :

| Moment | Outil | Ce qu'il fait |
|---|---|---|
| Avant l'enregistrement | Liste noire (`moderation.filtres.mots_trouves`) | Le formulaire refuse un texte qui contient un mot interdit, et dit lequel |
| Après la publication | Signalement | Un membre validé signale un contenu à l'équipe, avec un motif facultatif |
| Après un signalement | Retrait dans le back-office | L'équipe cache le contenu ; l'action est notée dans l'historique de l'admin |

Un contenu retiré est **caché, pas supprimé** : un article passe au statut « Refusé », un post ou un commentaire passe à `retire=True`. Son auteur ne peut plus le supprimer lui-même (`retire=False` dans les vues de suppression), pour que l'équipe garde la trace.

Où en est chaque contenu :

| Contenu | Liste noire | Signalement | Retrait |
|---|---|---|---|
| Article | oui | oui (#122) | oui |
| Post | oui (#123) | prévu (#148) | oui |
| Commentaire d'article (#131) | oui | plus tard (#150) | oui |
| Commentaire de post (#146) | oui | plus tard (même issue) | oui |

## Raisons

1. **Un petit réseau :** le site s'adresse à la communauté d'une seule école (anciens élèves, étudiants, personnel). On y publie peu, et entre personnes qui se connaissent ou partagent la même école. Une validation de chaque contenu avant publication serait disproportionnée pour un réseau de cette taille : nous laissons les membres publier librement.
2. **Les auteurs sont connus :** seuls les membres validés par l'école peuvent écrire, sous leur vrai nom. Le risque d'abus est faible.
3. **Peu de temps pour l'équipe :** l'équipe de l'école ne peut pas relire chaque article, post ou commentaire avant sa publication. Une validation préalable ferait attendre les membres, parfois plusieurs jours.
4. **Le réseau doit rester vivant :** un post ou un commentaire qui n'apparaît qu'après validation ne sert plus à grand-chose.
5. **La liste noire bloque l'essentiel avant publication**, sans demander de travail à l'équipe.
6. **Garder une trace :** cacher au lieu de supprimer permet à l'équipe de revoir un contenu retiré en cas de litige.

## Limites acceptées

Si le réseau grandit beaucoup, ou si les abus deviennent fréquents, cette décision sera à revoir : par exemple, une validation des articles seulement, ou pour les nouveaux membres.

- Un contenu inapproprié peut rester visible jusqu'à ce qu'un membre le signale et que l'équipe le retire.
- La liste noire se contourne en changeant l'orthographe d'un mot : elle filtre l'évident, pas tout.
- Pour la bascule, les posts et les commentaires ne peuvent pas encore être signalés : la liste noire et le retrait dans le back-office suffisent (décision de M. Robert sur #148).

## Ce qui reste à décider

- Le signalement des commentaires : un seul mécanisme pour les commentaires d'articles et de posts, plutôt que deux modèles presque identiques (piste de M. Robert, à discuter avant de commencer).
- La confirmation avant qu'un membre supprime son propre contenu : proposition d'une petite fenêtre de confirmation pour un post ou un commentaire, et d'une page de confirmation pour un compte (#173).
