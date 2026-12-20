# Procédure de bascule : données, comptes et annonce

Issue #177 (Luc). La marche à suivre pour passer de Datalumni au nouveau site, **pour la partie données et comptes**. Elle est écrite pour être déroulée sans l'équipe du stage : chaque étape dit la commande, ce qu'on doit voir, et quoi faire sinon.

Le DNS, l'hébergement, le service d'envoi et le certificat sont des **prérequis**, décrits dans [06-points-durs.md](06-points-durs.md) : cette page les cite sans les décider.

Les commandes supposent que le site tourne avec Docker Compose sur le serveur, comme en développement (`docker compose exec web …`). Si la production utilise un autre fichier ou un autre nom de service : À COMPLÉTER.

## Qui fait quoi

| Qui | Rôle |
|---|---|
| **M. Robert** | Serveur, déploiement, DNS, service d'envoi ; déroule le jour J |
| **M. Chenut** | Domaine, hébergement, DPO, relation avec Datalumni (lecture seule, dernier export) |
| **Les administrateurs du site** | Comptes à compléter après l'import ; demandes de changement d'adresse |

## 1. Avant (les jours qui précèdent)

**Prérequis, à cocher** (détails dans [06-points-durs.md](06-points-durs.md)) :
- [ ] le domaine `bessieres-alumni.org` est contrôlé par l'ENC (il expire le 25 mars 2027) ;
- [ ] le serveur de production tourne, avec des sauvegardes quotidiennes ;
- [ ] `ALLAUTH_TRUSTED_PROXY_COUNT` est réglé dans le `.env` du serveur : le nombre de proxys devant le site, à demander à l'hébergeur (0 s'il n'y en a aucun). Les limites de connexion et d'inscription comptent par adresse IP : à 0 derrière un proxy, tous les visiteurs ont l'adresse du proxy, et le jour de l'annonce, la limite bloquerait tout le monde. La valeur doit être exacte : trop grande, la connexion renvoie une erreur 500, ou un visiteur peut fausser son adresse et contourner les limites ;
- [ ] la durée de cache DNS (TTL) est réduite quelques jours avant ;
- [ ] le service d'envoi est prêt, avec SPF, DKIM et DMARC sur le domaine ;
- [ ] les CGU et la politique de confidentialité de l'ENC sont publiées ;
- [ ] la date et l'heure de la lecture seule sont convenues avec Datalumni.

**Les anciens articles** (#175) : le fichier `articles.json` et ses images sont dans le dépôt privé `alumni-donnees`, dossier `anciens-articles/` (décision 0006). La veille, regarder le blog de Datalumni : un article publié depuis le dernier ajout (15 articles au 15 décembre 2026) est à ajouter au fichier, avec la méthode de [contenus-et-vie-du-reseau.md](contenus-et-vie-du-reseau.md).

**Une migration à blanc sur le serveur**, avec un export récent, dans une base à part : mêmes étapes que le jour J (§ 2), pour mesurer la durée sur le vrai serveur et lire un premier bilan. Puis supprimer cette base et ce fichier. La marche à suivre en local est dans [recette/migration.md](recette/migration.md).

**L'annonce, envoyée avant la bascule** aux comptes activés (§ 4.1, décision du 30 novembre, #86) : elle donne la date d'ouverture et l'adresse de la page de connexion.

## 2. Le jour J

### 2.1 Récupérer le dernier export

1. Datalumni passe en **lecture seule** : plus personne ne peut s'inscrire ni modifier son profil.
2. Récupérer le **dernier `directory.csv`** et le déposer **directement sur le serveur**, dans `exports/`. Jamais sur un poste personnel, jamais dans le dépôt, une issue, Slack ou une IA (décision 0006).
3. Déposer de même le dossier `anciens-articles/` d'`alumni-donnees` (le fichier `articles.json` et ses images) dans `exports/` : **ce dossier seulement**, pas tout le dépôt.

### 2.2 Créer les tables

```bash
docker compose exec web python manage.py migrate
```

→ la liste des migrations, puis rien d'autre. Si les tables existent déjà : « No migrations to apply ». Environ 5 s.

### 2.3 Importer

**Sur une base vide, et avant de créer le moindre compte** (voir 2.6) :

```bash
docker compose exec web python manage.py importer_datalumni exports/directory.csv --rapport exports/rapport-bascule.txt
```

→ « N membres créés, 0 mis à jour, 0 ignorés, en … s. », le nombre de formations, puis le bilan (2.4), les titres des cas à vérifier, et « Rapport complet : exports/rapport-bascule.txt ». Environ 10 s.

Une erreur au milieu annule tout : la base n'est jamais à moitié importée. On peut corriger et relancer.

Puis les anciens articles, repris de Datalumni avec leur adresse et leur date d'origine (#175) :

```bash
docker compose exec web python manage.py importer_anciens_articles exports/anciens-articles/articles.json
```

→ « 15 articles créés, 0 mis à jour. » Quelques secondes. Si un article a une erreur, la commande dit lequel et n'écrit **aucun** article : corriger le fichier et relancer.  **À ne plus relancer une fois le site ouvert** (voir [contenus-et-vie-du-reseau.md](contenus-et-vie-du-reseau.md)).

### 2.4 Lire le bilan

| Ligne du bilan | Ce qu'on attend | Si ce n'est pas le cas |
|---|---|---|
| « N comptes, dont A activés » | N = le nombre de lignes de l'export (6138 au relevé du 25/11/2026) ; A = les comptes activés chez Datalumni (1233 au relevé) | Moins de comptes : lire les « Ignorés » du rapport (adresse vide, catégorie inconnue, adresse en double) |
| « A dans l'annuaire » | **Le même nombre A** que la ligne au-dessus | Ne pas ouvrir : l'annuaire montrerait des comptes jamais activés, ou en cacherait |
| « 0 mots de passe définis, 0 adresses vérifiées » | **0 et 0** : personne n'est encore venu | Ne pas ouvrir : la base n'était pas vide |
| « F formations, dont … sans site et … sans promo » | Du même ordre qu'à la migration à blanc | Comparer avec la migration à blanc sur le serveur |
| « K sans catégorie » | Quelques comptes (5 au relevé) | Voir 2.5 |

Si une ligne n'est pas bonne et qu'on ne comprend pas pourquoi : **revenir en arrière** (§ 3).

### 2.5 Compléter les comptes signalés

Le rapport liste les cas à vérifier, **avec l'identifiant Datalumni seulement**. Pour retrouver un compte : back-office, **Membres**, coller l'identifiant dans la recherche.

- **Sans catégorie** : à compléter **avant d'ouvrir** (décidé le 7/12) ; le back-office oblige à choisir une catégorie pour enregistrer.
- Les autres cas (plusieurs diplômes, deux sites, homonymes…) peuvent attendre l'ouverture. Ce qu'ils veulent dire : [migration/import-membres.md](migration/import-membres.md), « Lire le rapport ». **Ne jamais fusionner deux homonymes sans preuve.**

Le rapport contient des identifiants de personnes réelles : il reste sur le serveur. On ne cite que des nombres en dehors.

### 2.6 Créer les comptes d'administration

**Après l'import seulement.** Un compte créé avant, avec une adresse de l'export, ferait ignorer la ligne de cette personne à l'import (« adresse déjà utilisée »).

- Pour un membre de l'équipe **présent dans l'export** : il se connecte d'abord comme tout le monde (§ 4.2), puis un administrateur lui donne ses droits dans le back-office.
- Le premier compte d'administration : `docker compose exec web python manage.py createsuperuser`, avec une adresse **absente de l'export**. Il apparaît dans l'annuaire : le retirer dans ses paramètres si besoin.

### 2.7 Vérifier avant d'ouvrir

Avec l'adresse provisoire du serveur (À COMPLÉTER), connecté avec le compte d'administration :
- l'annuaire affiche **A membres** (plus le compte d'administration s'il y est) ;
- un ancien lien `/profile/<identifiant>` d'un membre activé mène à sa fiche ; `/directory` mène à l'annuaire ;
- le blog affiche les 15 anciens articles avec leur image, et un ancien lien `/blog/<adresse>` mène au bon article ;
- `/connexion/` avec l'adresse d'un membre de l'équipe : la page « Modifiez votre mot de passe » ou « Bienvenue ! », et l'e-mail part bien (vérifier qu'il arrive et n'est pas classé en spam).
- le réglage du proxy (§ 1) : `docker compose exec web python manage.py shell -c "from django.conf import settings; print(settings.ALLAUTH_TRUSTED_PROXY_COUNT)"` affiche le nombre donné par l'hébergeur, et la connexion par mot de passe du compte d'administration (`/compte/login/`) a fonctionné : une valeur trop grande y provoque une erreur 500.

Puis M. Robert fait pointer le domaine vers le nouveau serveur.

## 3. Revenir en arrière

Tant que le domaine n'a pas basculé, **Datalumni reste en place** : rien n'est perdu.
- Bilan faux, cause comprise : corriger, **vider la base**, et reprendre à 2.2.
- Cause incomprise : reporter la bascule, et rouvrir Datalumni en écriture.

Après la bascule du domaine, ne plus vider la base : des membres ont commencé à se connecter. Une relance de l'import reste possible (elle ne touche pas un membre déjà venu), mais seulement avec un export plus récent et une raison précise.

## 4. Les membres : annonce, premières connexions, demandes

### 4.1 L'annonce

**Elle donne l'adresse de la page de connexion, pas un lien personnel** (décidé le 7/12) : le lien de première connexion ne dure qu'une heure ; le membre le demande lui-même en se présentant.

**Décidé par M. Robert le 30 novembre** ([#86](https://github.com/enc-bessieres/alumni/issues/86#issuecomment-7282568807)) :
- **un seul e-mail, avant la bascule, aux comptes activés** chez Datalumni (1233 au relevé) ;
- **aucun lien de mot de passe** : le site n'en envoie que lorsque le membre le demande, ce qui protège aussi contre l'hameçonnage ;
- **rien aux 4905 comptes jamais activés** pour l'instant : ils sont importés, et restent hors de l'annuaire tant qu'ils n'ont pas défini leur mot de passe.

**La liste des adresses** des comptes activés, une par ligne, extraite de l'export le plus récent, sur le serveur (seulement la colonne `email`, pour ne rien envoyer d'autre au service d'envoi) :

```bash
docker compose exec -T web python -c "
import csv
lignes = csv.DictReader(open('exports/directory.csv', encoding='utf-8-sig'))
adresses = sorted({l['email'].strip().lower() for l in lignes if l['email'].strip() and l['account_status'] == 'True'})
open('exports/adresses-annonce.csv', 'w', encoding='utf-8').write('email\n' + ''.join(a + '\n' for a in adresses))
print(len(adresses), 'adresses écrites dans exports/adresses-annonce.csv')"
```

**Le texte proposé** :

> Objet : Le réseau des anciens de l'ENC Bessières change de site
>
> Bonjour,
>
> Le [date : À COMPLÉTER], le réseau des anciens de l'ENC Bessières passe sur un nouveau site, géré par l'école, à la même adresse : www.bessieres-alumni.org. Votre compte et vos diplômes y seront repris.
>
> À votre première connexion, allez sur https://www.bessieres-alumni.org/connexion/ et saisissez votre adresse e-mail : vous recevrez un lien pour modifier votre mot de passe.
>
> Vous n'avez plus accès à cette adresse ? Sur la même page, choisissez « Je n'ai plus accès à mon adresse e-mail » : l'équipe vérifiera votre identité et la changera.
>
> Les conditions d'utilisation et la politique de confidentialité de l'école : À COMPLÉTER (liens).
>
> L'équipe de l'ENC Bessières

### 4.2 Les premières connexions

Rien à faire : chaque membre demande son lien en saisissant son adresse. Les envois sont limités par adresse, pour qu'on ne puisse ni inonder une boîte, ni tester des adresses en série.

### 4.3 « Je n'ai plus accès à mon adresse e-mail »

Les demandes arrivent dans le back-office, **Demandes de changement d'adresse**, visibles des administrateurs seulement (#153, PR #157). Pour chacune :
1. comparer le nom, la promo et le diplôme avec le compte de l'ancienne adresse : c'est une aide, **jamais une preuve** (n'importe qui peut taper l'adresse d'un autre) ; en cas de doute, demander une preuve par un autre moyen ;
2. si l'identité est établie, cliquer sur **Changer l'adresse et envoyer le lien**, en bas de la demande : l'adresse du compte est remplacée, la demande passe à « Traitée », et le membre reçoit à sa nouvelle adresse le lien de première connexion (ou, s'il avait déjà un mot de passe, un message qui le prévient). Si aucun compte n'est relié à la demande (ancienne adresse mal tapée), le choisir d'abord dans le champ « Compte de l'ancienne adresse », enregistrer, puis cliquer sur le bouton ;
3. sinon, passer la demande à « Refusée ».

Environ 220 membres actifs ont une adresse de l'école sans doute fermée (#86) : ils ne recevront ni l'annonce ni le lien. Il faut s'attendre à ces demandes dès l'ouverture.

### 4.4 Les adresses qui rejettent l'annonce

Le service d'envoi les liste. Le site ne les marque pas encore comme invalides : les garder dans le service d'envoi, pour ne plus y écrire.

## 5. Ensuite

- **Supprimer du serveur** l'export, le rapport et la liste des adresses dès que la bascule est validée : ils contiennent des données personnelles.
- Le contrat Datalumni et le domaine actuel finissent le 25 mars 2027.

## Durées mesurées

| Étape | Migration à blanc n° 2 (10/12/2026, export factice, poste de développement) |
|---|---|
| Migrations sur base vide | 5,3 s |
| Import (6138 comptes, 5828 formations) | 8 s (10,6 s pour la commande complète) |
| **Données en tout** | **environ 16 s** |

Sur le vrai fichier, mesuré sur un poste de l'équipe : 6138 comptes en 7,7 s. À mettre à jour après la migration à blanc sur le serveur.
