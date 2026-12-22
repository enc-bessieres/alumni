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

Ce compte entre tout de suite dans le back-office, par `/admin/`. Pour qu'il entre aussi par la page de connexion du site, il lui faut une adresse vérifiée et une inscription validée, comme tout membre. `createsuperuser` ne passe pas par l'inscription : cette commande le fait pour chaque compte d'administration.

```bash
docker compose exec web python manage.py shell -c "
from allauth.account.models import EmailAddress
from membres.models import Membre
for m in Membre.objects.filter(is_superuser=True):
    EmailAddress.objects.update_or_create(user=m, email=m.email, defaults={'verified': True, 'primary': True})
    m.statut_inscription = Membre.StatutInscription.VALIDEE
    m.save()
    print('prêt :', m.email)
"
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

## Les e-mails

### Par défaut : rien ne sort

Avec le fichier `.env` d'exemple, le site n'envoie rien à l'extérieur : les e-mails (lien de première connexion, vérification d'adresse) arrivent dans Mailpit, qui n'est pas ouvert sur Internet. **Conséquence : personne ne peut s'inscrire pour de bon**, puisque le lien de vérification n'arrive dans aucune vraie boîte. Depuis votre poste, pour lire cette boîte de test :

```bash
ssh -L 8025:localhost:8025 root@ADRESSE-DU-SERVEUR
```

Tant que cette fenêtre reste ouverte, la boîte se lit sur `http://localhost:8025`.

### Envoyer de vrais e-mails

Pour que l'inscription et la première connexion fonctionnent vraiment, il faut un service d'envoi qui accepte le SMTP. La recette utilise Brevo, dont l'offre gratuite suffit ; tout autre service se branche de la même façon.

1. **Déclarer le domaine d'envoi chez le service**, et créer dans la zone DNS les enregistrements qu'il demande (signature DKIM, règle DMARC). Sans eux, les e-mails partent mais finissent en courrier indésirable.
2. **Générer une clé SMTP** chez le service. Ce n'est ni le mot de passe du compte, ni une clé d'API.
3. **Remplir le fichier `.env`** du serveur, à la place des lignes `EMAIL_HOST=mailpit` et `EMAIL_PORT=1025` :

   ```text
   EMAIL_HOST=smtp-relay.brevo.com
   EMAIL_PORT=587
   EMAIL_HOST_USER=l'identifiant SMTP donné par le service
   EMAIL_HOST_PASSWORD=la clé SMTP
   EMAIL_USE_TLS=1
   DEFAULT_FROM_EMAIL=alumni@le-domaine-declare.fr
   ```

   L'adresse d'expédition doit être sur le domaine déclaré. Elle n'a pas besoin d'exister comme boîte de réception.
4. **Relancer le site** pour qu'il lise ces valeurs, puis essayer avec une vraie adresse :

   ```bash
   docker compose up -d
   docker compose exec web python manage.py sendtestemail votre.adresse@exemple.fr
   ```

À savoir :

- Les faux membres ont des adresses en `@exemple.test`, qui n'existent pas : un e-mail qui leur est destiné est rejeté. Pour essayer la première connexion, donnez d'abord à un faux membre une adresse que vous lisez, dans le back-office.
- Un nouvel inscrit reste « en attente » après avoir cliqué sur son lien : un validateur l'accepte ensuite (décision 0005).
- Le service peut ajouter un lien « Se désabonner » aux e-mails. À vérifier avant la production : un membre qui clique dessus ne doit pas perdre son lien de connexion.
- Si le service le permet, limitez la clé SMTP à l'adresse IP du serveur.

## Donner un fichier à une commande

Le code est dans l'image, sans dossier partagé avec le serveur : un fichier posé à côté du projet n'est pas visible du site. Pour qu'une commande lise un fichier (export à importer, anciens articles), on le copie d'abord dans le conteneur.

Exemple avec les articles de l'ancien site (`docs/contenus-et-vie-du-reseau.md`). Depuis un poste qui a le dossier `sources/` à jour :

```bash
scp -r sources/anciens-articles root@ADRESSE-DU-SERVEUR:/root/
```

Puis sur le serveur, depuis `deploiement/` :

```bash
docker compose cp /root/anciens-articles web:/tmp/anciens-articles
docker compose exec web python manage.py importer_anciens_articles /tmp/anciens-articles/articles.json
```

La commande répond « 15 articles créés, 0 mis à jour ». Les images des articles sont rangées dans le volume des fichiers envoyés : elles survivent aux mises à jour. Le dossier copié dans `/tmp` disparaît au prochain redémarrage du conteneur, ce qui est voulu.

Même méthode pour `importer_datalumni`, avec le fichier `directory.csv` (`docs/bascule.md`).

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

## Un autre site sur le même serveur

Le serveur peut servir un autre site que l'alumni. C'est le cas de Villa Delice
(`piscine.fun`). Un seul programme peut écouter les ports 80 et 443 : le Caddy de cette pile sert
donc tous les sites, et chaque autre site garde sa propre pile Docker et sa propre base.

- **Le réseau `sites`.** Cette pile le crée, et seul Caddy y est branché. L'autre site y branche son
  conteneur web, sous un nom que Caddy appelle. Il ne voit ni la base ni le site de l'alumni.
- **Le dossier `deploiement/autres-sites/`.** Il contient un fichier par site (`nom.caddy`, même
  syntaxe que le `Caddyfile`), fourni par le dépôt de ce site. Git l'ignore : il est propre à
  chaque serveur. Sans fichier, Caddy se comporte comme avant.

Pour ajouter ou modifier un site, déposer son fichier puis recharger Caddy, sans couper
l'alumni :

```bash
cp ~/autre-site/deploiement/caddy/site.caddy ~/alumni/deploiement/autres-sites/
cd ~/alumni/deploiement && docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile
```

Le `docker compose down` de cette pile ne peut pas retirer le réseau `sites` tant qu'un autre site
y est branché. Il le signale et continue.

## Résumé de la semaine par e-mail

La commande `envoyer_resume_hebdo` envoie à chaque membre validé un e-mail court : nouveaux articles, événements des 30 jours à venir, nouvelles offres, activité du fil, et ce qui l'attend (messages non lus, demandes de mentorat). Sans nouveauté, rien ne part. Un membre ne le reçoit pas deux fois en moins de 7 jours et l'arrête dans Paramètres.

Elle se lance **tous les jours** : `--maximum` (250 par défaut) étale l'envoi sur plusieurs jours, pour rester sous la limite quotidienne du service d'e-mails (300 par jour avec le compte gratuit de Brevo).

Pour voir combien d'e-mails partiraient, sans rien envoyer :

```bash
cd ~/alumni/deploiement && docker compose exec -T web python manage.py envoyer_resume_hebdo --essai
```

Pour s'en envoyer un à soi :

```bash
cd ~/alumni/deploiement && docker compose exec -T web python manage.py envoyer_resume_hebdo --adresse vous@exemple.org
```

Pour l'automatiser, tous les jours à 8 h : `crontab -e`, puis ajouter la ligne

```
0 8 * * * cd ~/alumni/deploiement && docker compose exec -T web python manage.py envoyer_resume_hebdo >> ~/resume-hebdo.log 2>&1
```

Les liens des e-mails utilisent l'adresse du site, déduite de `DJANGO_ALLOWED_HOSTS` (le premier nom) ; `ADRESSE_DU_SITE` dans `.env` la remplace si besoin.

## Connexion avec Google et LinkedIn

Sans réglage, le site n'affiche aucun bouton. Chaque bouton apparaît quand ses deux clés sont dans `deploiement/.env`. Les clés s'obtiennent gratuitement, avec un compte Google et un compte LinkedIn.

Dans les deux cas, on déclare l'**adresse de retour** : celle où Google ou LinkedIn renvoie le visiteur après l'avoir reconnu. Remplacez `alumni.enc-slam.cloud` par le domaine du site.

### Google

Fait pour la recette le 19 décembre 2026 ; les écrans sont ceux de cette date.

1. Ouvrir <https://console.cloud.google.com/>. Cliquer sur le nom du projet tout en haut, puis « Nouveau projet » : « Alumni ENC Bessières ». Un projet à part, car l'écran « Connectez-vous à … » de Google porte un seul nom par projet.
2. Tuile **API et services**, puis **Écran de consentement OAuth** dans le menu de gauche. Google déroule quatre étapes :
   - *Informations sur l'application* : le nom (`Alumni ENC Bessières`) et une adresse d'assistance ;
   - *Cible* : **Externe**. « Interne » réserverait la connexion aux comptes de l'organisation Google, et les anciens ont des adresses personnelles ;
   - *Coordonnées* : une adresse e-mail ;
   - *Terminer* : accepter les règles, puis « Créer ».
3. Menu de gauche **Clients › Créer un client** :
   - type d'application : « Application Web » ;
   - « Origines JavaScript autorisées » : vide ;
   - « URI de redirection autorisés » : `https://alumni.enc-slam.cloud/compte/google/login/callback/`
4. Google affiche l'ID client et le code secret. **Télécharger le fichier JSON** tout de suite : le code secret n'est plus affiché en entier ensuite. Ce fichier ne va pas dans le dépôt.
5. Menu de gauche **Audience › Publier l'application**. Sans cela, l'application reste « en test » et seules les adresses ajoutées à la main peuvent se connecter.
6. Sur le serveur, ajouter à `deploiement/.env` les lignes `GOOGLE_CLIENT_ID=` (la valeur `client_id` du fichier) et `GOOGLE_CLIENT_SECRET=` (la valeur `client_secret`).

### LinkedIn

Fait pour la recette le 19 décembre 2026 ; les écrans sont ceux de cette date.

1. Ouvrir <https://www.linkedin.com/developers/apps>, « Create app » :
   - *App name* : `Alumni ENC Bessières` ;
   - *LinkedIn Page* : la page de l'école, que LinkedIn impose pour rattacher l'application ;
   - *App logo* : obligatoire, une image carrée.
2. Onglet **Products** : sur la ligne « Sign In with LinkedIn using OpenID Connect », « Request access ». L'accord est immédiat.
3. Onglet **Auth**, « Authorized redirect URLs for your app » : ajouter `https://alumni.enc-slam.cloud/compte/oidc/linkedin/login/callback/`, barre oblique finale comprise, puis « Update ».
4. Toujours dans l'onglet **Auth** : relever le « Client ID » et le « Primary Client Secret ».
5. Sur le serveur, ajouter à `deploiement/.env` les lignes `LINKEDIN_CLIENT_ID=` et `LINKEDIN_CLIENT_SECRET=`.

Si celui qui crée l'application n'administre pas la page de l'école, un administrateur de la page doit la valider : onglet **Settings**, bouton « Verify », qui donne un lien à lui transmettre.

### Appliquer

```bash
cd ~/alumni/deploiement && docker compose up -d
```

Pour vérifier que les lignes sont bien dans le fichier : `grep GOOGLE .env` (ou `grep LINKEDIN .env`).

Les boutons « Continuer avec Google » et « Continuer avec LinkedIn » apparaissent sur les pages de connexion et d'inscription.

### Ce qui se passe ensuite

| Le visiteur | Résultat |
|---|---|
| Son adresse est celle d'un compte du site (importé de Datalumni ou créé ici) | Il entre sur ce compte, sans mot de passe ni e-mail de vérification |
| Son adresse est inconnue du site | Il termine son inscription (catégorie, CGU), puis attend la validation de l'équipe |
| Son inscription a été refusée | Il n'entre pas |

Le lien se fait par l'adresse e-mail : un ancien qui a changé d'adresse depuis Datalumni ne retrouvera pas son compte ainsi. Il passe par « Je n'ai plus accès à mon adresse e-mail ».

## Carte des membres

La carte (`/carte/`) place chaque ville d'après ses coordonnées, cherchées une fois auprès du service public `geo.api.gouv.fr` puis gardées dans la table « Villes ». Seul le nom de la ville est envoyé, jamais celui d'un membre.

```bash
cd ~/alumni/deploiement && docker compose exec -T web python manage.py geocoder_villes
```

La commande ne cherche que les villes encore inconnues : on peut la relancer sans risque. Pour l'automatiser, toutes les nuits à 3 h : `crontab -e`, puis ajouter la ligne

```
0 3 * * * cd ~/alumni/deploiement && docker compose exec -T web python manage.py geocoder_villes >> ~/carte.log 2>&1
```

## Anniversaires de promo

L'année de ses 5, 10, 15 ans…, le groupe d'une promo affiche un bandeau qui propose des retrouvailles. La commande `annoncer_anniversaires_de_promo` prévient en plus ses membres, une fois, par la cloche du site (aucun e-mail). Pour voir combien de groupes sont concernés, sans rien annoncer :

```bash
cd ~/alumni/deploiement && docker compose exec -T web python manage.py annoncer_anniversaires_de_promo --essai
```

Pour l'automatiser, tous les jours à 9 h (un anniversaire n'est annoncé qu'une fois par an) : `crontab -e`, puis ajouter la ligne

```
0 9 * * * cd ~/alumni/deploiement && docker compose exec -T web python manage.py annoncer_anniversaires_de_promo >> ~/anniversaires.log 2>&1
```

## Retirer les fausses données de la recette

Une fois les vrais comptes importés, les faux membres faussent l'annuaire, la carte et le tableau de bord. Pour les retirer sans les recréer :

```bash
cd ~/alumni/deploiement && docker compose exec web python manage.py charger_donnees_dev --retirer
```

La commande efface les faux membres (adresses de la forme `prenom.nom.12@exemple.test`), les fausses offres et les faux événements, avec ce que les faux membres ont écrit. Les comptes importés et les comptes créés à la main ne sont pas touchés. Pour les remettre, relancer `charger_donnees_dev` sans option.

## Tableau de bord de pilotage

La page `/pilotage/` montre le réseau en chiffres : comptes et membres activés, arrivées mois par mois, ce qui attend une décision, l'activité de la période, le taux d'activation par catégorie, promo et diplôme, les profils remplis, les entreprises, secteurs et villes. Elle ne montre aucun nom de membre, et tout s'exporte vers un tableur.

Pour y donner accès à quelqu'un (direction, enseignant qui anime le réseau) : back-office › Membres › sa fiche › champ « Groupes » › ajouter **Pilotage** › Enregistrer. Le lien « Tableau de bord » apparaît alors dans le menu de son compte. Ce groupe ne donne rien d'autre : ni back-office, ni accès aux comptes. Les administrateurs voient déjà le tableau.

## Envois groupés

Menu du compte › **Envois groupés** (groupe « Administrateur ») : on écrit un message, on choisit à qui avec les filtres de l'annuaire (catégorie, site, diplôme, promo, secteur), la page dit à combien de membres il part et montre l'e-mail tel qu'il sera reçu, puis on envoie.

- Destinataires : les membres validés, dont le compte est activé, et qui n'ont pas décoché « Recevoir les messages de l'école par e-mail » dans leurs Paramètres. Les comptes importés jamais ouverts ne reçoivent rien.
- Les e-mails partent par lots de 20 tant que la page d'avancement reste ouverte. Un envoi interrompu se reprend sur sa page : rien ne part deux fois.
- **Limite du jour :** `ENVOIS_PAR_JOUR` dans `.env` (250 par défaut, car l'offre gratuite de Brevo s'arrête à 300 e-mails par jour). Au-delà, la suite attend le lendemain. À relever avec le forfait du service d'envoi.
- Aucune tâche planifiée n'est nécessaire.

## Rappel des événements

La commande `rappeler_evenements` prévient chaque inscrit, par la cloche du site et par e-mail, quand l'événement commence dans moins de 24 heures. Un inscrit n'est rappelé qu'une fois par événement.

Pour voir combien de rappels partiraient, sans rien envoyer :

```bash
cd ~/alumni/deploiement && docker compose exec -T web python manage.py rappeler_evenements --essai
```

Pour l'automatiser, toutes les heures : `crontab -e`, puis ajouter la ligne

```
0 * * * * cd ~/alumni/deploiement && docker compose exec -T web python manage.py rappeler_evenements >> ~/rappels.log 2>&1
```

Sans cette ligne, aucun rappel ne part.

Une ville étrangère ou un pays n'est pas trouvé : ses coordonnées se saisissent à la main dans le back-office › Villes.
