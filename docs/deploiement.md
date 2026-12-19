# Mettre le site sur un serveur

Cette page décrit le serveur de **recette** : le site tel qu'il sera en production, mais avec les fausses données et sans envoi d'e-mails réels. La production se déploie de la même façon ; ce qui change est à la fin.

Les fichiers sont dans le dossier `deploiement/`. Le `compose.yaml` à la racine du dépôt reste celui du développement.

## Ce qui tourne sur le serveur

| Conteneur | Rôle | Ouvert sur Internet |
|---|---|---|
| `caddy` | Reçoit les visiteurs, porte le HTTPS, sert les images envoyées | Oui : ports 80 et 443 |
| `web` | Le site Django | Non : seulement par Caddy |
| `db` | PostgreSQL | Non |
| `mailpit` | La boîte de test : aucun e-mail ne sort | Non : par un tunnel SSH |

Caddy obtient et renouvelle seul le certificat HTTPS, auprès de Let's Encrypt.

La pile s'appelle `alumni-serveur` : ses conteneurs et ses volumes portent ce préfixe. Elle ne se confond pas avec la pile de développement, `alumni`, si les deux se trouvent un jour sur la même machine.

**Toutes les commandes de cette page se lancent sur le serveur**, une fois connecté en SSH : la ligne de commande commence alors par `root@`. Lancée sur un poste Windows, la pile ne démarre pas, parce que Git y convertit les fins de ligne.

## Ce qu'il faut avant de commencer

- Un serveur Linux avec Docker et son extension `compose` (`docker compose version` répond).
- Un nom de domaine, avec un enregistrement DNS de type **A** qui pointe vers l'adresse IP du serveur. Vérification : `ping alumni.exemple.fr` répond avec cette adresse.
- Les ports 80 et 443 libres sur le serveur.

Dans la suite, `alumni.exemple.fr` désigne l'adresse du site.

## Première installation

Sur le serveur, connecté en SSH :

```bash
git clone https://github.com/enc-bessieres/alumni.git
cd alumni/deploiement
cp .env.example .env
```

Fabriquez trois valeurs aléatoires, une par ligne `A-CHANGER` du fichier `.env` :

```bash
docker run --rm python:3.13-slim python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Ouvrez `.env` (`nano .env`) et remplissez :

| Variable | Valeur |
|---|---|
| `DOMAINE` et `DJANGO_ALLOWED_HOSTS` | L'adresse du site, sans `https://` |
| `DJANGO_SECRET_KEY` | Une valeur aléatoire |
| `POSTGRES_PASSWORD` | Une autre valeur aléatoire |
| `MOT_DE_PASSE_DONNEES_DEV` | Le mot de passe commun des faux membres : à donner aux testeurs |
| `DEFAULT_FROM_EMAIL` | L'adresse d'expédition affichée dans les e-mails |

Ce fichier ne quitte jamais le serveur : il n'est ni versionné, ni copié dans l'image.

Lancez le site :

```bash
docker compose up -d --build
```

Le premier lancement construit l'image et prend quelques minutes. Les migrations s'appliquent toutes seules au démarrage.

Créez votre compte d'administration, puis chargez les fausses données :

```bash
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py charger_donnees_dev
```

## Vérifier

| Vérification | Résultat attendu |
|---|---|
| `docker compose ps` | Quatre conteneurs « running » |
| `https://alumni.exemple.fr/sante/` | Une réponse, avec le cadenas du navigateur |
| `https://alumni.exemple.fr/` | La page d'accueil, avec ses couleurs et son logo |
| `https://alumni.exemple.fr/admin/` | Le back-office, avec votre compte |
| Connexion avec un faux membre | Son adresse se lit dans le back-office ; le mot de passe est `MOT_DE_PASSE_DONNEES_DEV` |

Si le certificat n'arrive pas, regardez `docker compose logs caddy` : le plus souvent, le nom de domaine ne pointe pas encore vers le serveur.

## Lire les e-mails de la recette

Le site n'envoie rien à l'extérieur : les e-mails (lien de première connexion, vérification d'adresse) arrivent dans Mailpit, qui n'est pas ouvert sur Internet. Depuis votre poste :

```bash
ssh -L 8025:localhost:8025 root@ADRESSE-DU-SERVEUR
```

Tant que cette fenêtre reste ouverte, la boîte se lit sur `http://localhost:8025`.

## Mettre à jour le site

```bash
cd alumni
git pull
cd deploiement
docker compose up -d --build
```

Les migrations s'appliquent au redémarrage. Les données, les images envoyées et les certificats sont dans des volumes : ils survivent à la mise à jour.

## Sauvegarder et restaurer la base

```bash
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > sauvegarde-$(date +%F).sql
```

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"' < sauvegarde-2026-12-20.sql
```

En recette, la base ne contient que des fausses données : `charger_donnees_dev` la remet en état. En production, la sauvegarde doit être quotidienne et sortir du serveur.

## Commandes utiles

| Pour… | Commande, depuis `deploiement/` |
|---|---|
| Voir ce qui tourne | `docker compose ps` |
| Lire les journaux du site | `docker compose logs -f web` |
| Redémarrer le site | `docker compose restart web` |
| Tout arrêter, en gardant les données | `docker compose down` |
| Ouvrir une console Django | `docker compose exec web python manage.py shell` |

Ne lancez jamais `docker compose down -v` sur un serveur : l'option `-v` efface la base, les images envoyées et les certificats.

## Répéter la bascule avec les vrais exports

La recette peut servir à répéter l'import (`docs/bascule.md`). Dès que de vraies données y entrent, le serveur n'est plus une simple recette :

- protégez l'entrée par un mot de passe, dans le `Caddyfile` (directive `basic_auth`) ;
- retirez `FAUSSES_DONNEES=1` du fichier `.env`, pour que `charger_donnees_dev` ne puisse plus effacer de comptes ;
- déposez seulement le fichier à importer, pas tout le dépôt `alumni-donnees`.

## Ce qui change pour la production

| Sujet | Recette | Production |
|---|---|---|
| Adresse | Un sous-domaine de travail | L'adresse définitive du réseau |
| Indexation | Interdite (`X-Robots-Tag` dans le `Caddyfile`) | Retirer cette ligne |
| Fausses données | `FAUSSES_DONNEES=1` | Retirer la variable |
| E-mails | Mailpit | Le service d'envoi de l'école (`EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS=1`), avec SPF, DKIM et DMARC sur le domaine ; retirer le conteneur `mailpit` |
| Sauvegardes | Facultatives | Quotidiennes, copiées hors du serveur |
| Mentions légales | — | Compléter le téléphone, le directeur de la publication et l'hébergeur, dans le back-office |

À vérifier aussi avant d'ouvrir : `docs/bascule.md`, § 1.

## Choix à connaître

- **Caddy plutôt que Nginx :** il obtient et renouvelle le certificat sans configuration, et son fichier tient en vingt lignes.
- **`DJANGO_DEBUG=0` même en recette :** le mode débogage affiche le code et les réglages à quiconque provoque une erreur. La variable `FAUSSES_DONNEES=1` autorise à part le chargement des fausses données.
- **`DJANGO_HTTPS=1` :** Django sait que la page est en HTTPS grâce à l'en-tête que Caddy lui transmet, et n'envoie ses cookies que par HTTPS.
- **`ALLAUTH_TRUSTED_PROXY_COUNT=1` :** il y a un proxy, Caddy. Sans ce réglage, les limites de connexion par adresse IP viseraient tous les visiteurs à la fois.
- **Les fichiers statiques** (CSS, logo) sont servis par WhiteNoise, depuis Django ; les images envoyées par les membres le sont par Caddy, depuis un volume partagé.
