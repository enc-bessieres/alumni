# Recette : migration Datalumni et administration

Issue #162 (Luc). Ces scénarios permettent à n'importe qui de l'équipe de vérifier la migration **sans moi**. Chacun donne les étapes, le résultat attendu et une case à remplir : **OK**, ou **écart** avec une note.

**Uniquement avec l'export factice** (décision 0006) : jamais `sources/` ni un vrai fichier Datalumni. Les adresses, noms et identifiants cités ici sont inventés.

Les chiffres attendus sont ceux de l'export factice par défaut (graine 2026), relevés le 7/12/2026.

## Préparer (10 minutes)

On travaille dans une **base à part**, `alumni_blanc`, pour ne jamais toucher sa base de travail (`alumni`). Les commandes sont à lancer depuis le dossier du dépôt, la pile Docker démarrée.

1. Créer la base vide et ses tables :
   ```bash
   docker compose exec db dropdb -U alumni --if-exists alumni_blanc
   docker compose exec db createdb -U alumni alumni_blanc
   docker compose exec -e POSTGRES_DB=alumni_blanc web python manage.py migrate
   ```
2. Créer un compte d'administration de recette (adresse en `@exemple.test`, mot de passe au choix) :
   ```bash
   docker compose exec -e POSTGRES_DB=alumni_blanc web python manage.py createsuperuser
   ```
3. Générer l'export factice :
   ```bash
   docker compose exec web python manage.py generer_export_factice
   ```
   → « Export factice écrit : 6138 comptes → exports/datalumni-factice-directory.csv »
4. Ouvrir un second site, branché sur `alumni_blanc`, sur le port 8001 (le site habituel reste sur 8000) :
   ```bash
   docker compose run --rm --no-deps -d --name alumni-recette -p 8001:8000 -e POSTGRES_DB=alumni_blanc web python manage.py runserver 0.0.0.0:8000
   ```
   `--no-deps` évite de redémarrer la base et Mailpit.
5. Se connecter une première fois sur http://localhost:8001/compte/login/ avec le compte de recette. Le site demande de confirmer l'adresse : ouvrir le lien reçu dans Mailpit (http://localhost:8026).

Dans les scénarios, « lancer l'import » veut dire :

```bash
docker compose exec -T -e POSTGRES_DB=alumni_blanc web python manage.py importer_datalumni exports/datalumni-factice-directory.csv > exports/recette-import.txt
```

## Scénarios

### R1. Import sur une base vide

**Étapes** : lancer l'import, puis ouvrir `exports/recette-import.txt`.

**Attendu** :
- « 6138 membres créés, 0 mis à jour, 0 ignorés, en … s. » (une dizaine de secondes) ;
- « 5828 formations (diplôme, site et promo). » ;
- puis les cas à vérifier, avec leur nombre : plusieurs diplômes (121), deux sites (52), plusieurs catégories (12), sans catégorie (5), sans prénom ou sans nom (4), homonymes (128).

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R2. Bilan des comptes importés

Dépend de la PR #164 (bilan et option `--rapport`).

**Étapes** : relancer sur une base vide (étape 1 de « Préparer »), puis :

```bash
docker compose exec -e POSTGRES_DB=alumni_blanc web python manage.py importer_datalumni exports/datalumni-factice-directory.csv --rapport exports/recette-rapport.txt
```

**Attendu** : à l'écran, le résumé, puis « Bilan des comptes importés : » :
- « 6138 comptes, dont 1233 activés » : ceux activés chez Datalumni, puisque personne n'est encore venu ;
- « 1233 dans l'annuaire » ;
- « 0 mots de passe définis, 0 adresses vérifiées » : personne n'est encore venu ;
- « 5828 formations, dont 1146 sans site et 137 sans promo » ;
- « 5 sans catégorie ».

L'écran ne montre que les titres des cas à vérifier, puis « Rapport complet : exports/recette-rapport.txt ». Les identifiants sont dans le fichier.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R3. Le rapport ne contient aucune donnée personnelle

**Étapes** :
1. Chercher un « @ » dans le rapport (R1 ou R2) :
   ```powershell
   Select-String -Path exports/recette-import.txt -Pattern "@"
   ```
2. Copier un identifiant du rapport, par exemple le premier de « plusieurs diplômes ».
3. Dans le back-office (http://localhost:8001/admin/), **Membres**, le coller dans la recherche.

**Attendu** :
1. Aucune ligne trouvée : le rapport ne contient que des titres et des identifiants Datalumni (une suite comme `55f9d2d1-8563-…`), jamais de nom ni d'adresse.
2. La recherche trouve **1 membre** : on retrouve le compte à corriger à partir du rapport.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R4. Relance sans doublon

**Étapes** : relancer l'import une deuxième fois, sans vider la base.

**Attendu** : « 0 membres créés, 6138 mis à jour, 0 ignorés », toujours « 5828 formations », et les mêmes cas à vérifier. Aucun compte en double.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R5. L'annuaire ne montre que les comptes activés

**Étapes** :
1. Connecté avec le compte de recette, ouvrir http://localhost:8001/annuaire/.
2. Dans le back-office, **Membres**, filtrer « compte activé : Non » et ouvrir un membre. Noter son numéro dans l'adresse de la page (`/admin/membres/membre/<numéro>/change/`).
3. Ouvrir http://localhost:8001/annuaire/&lt;numéro&gt;/.
4. Recommencer avec un membre « compte activé : Oui ».

**Attendu** :
1. « 1234 membres » : les 1233 comptes activés chez Datalumni, plus le compte de recette.
2. —
3. Page introuvable (404) : un compte jamais activé n'a pas de fiche.
4. La fiche s'affiche.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R6. Première connexion d'un compte importé

**Étapes** :
1. Dans le back-office, copier l'adresse d'un membre « compte activé : Non » (une adresse en `@exemple.test`).
2. Se déconnecter (menu du prénom, « Déconnexion »).
3. Ouvrir http://localhost:8001/connexion/, saisir cette adresse, « Continuer ».
4. Ouvrir le lien reçu dans Mailpit (http://localhost:8026) et définir un mot de passe.
5. Recommencer les étapes 1 à 3 avec un membre « compte activé : Oui ».

**Attendu** :
3. « Bienvenue ! Pour activer votre compte, définissez votre mot de passe. » La page ne demande pas de mot de passe.
4. Le mot de passe est enregistré, et le membre peut ensuite se connecter normalement.
5. « Modifiez votre mot de passe » : le texte change pour un membre déjà inscrit chez Datalumni.

Avec la PR #145 : à l'étape 4, la page s'appelle « Définir mon mot de passe », l'adresse devient vérifiée et le compte entre dans l'annuaire (« compte activé : Oui » dans le back-office). Sans elle, le compte reste hors de l'annuaire.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R7. Un membre déjà venu n'est plus modifié

À faire après R6.

**Étapes** :
1. Dans le back-office, changer le nom du membre de R6 en « RECETTE ».
2. Faire de même pour un autre membre importé, qui n'a pas défini de mot de passe.
3. Relancer l'import.

**Attendu** :
- « 0 membres créés, 6137 mis à jour » et « 1 déjà venus sur le nouveau site : non modifiés par l'import. » ;
- le membre de R6 s'appelle toujours « RECETTE » : ses choix sur le nouveau site priment ;
- l'autre membre a retrouvé son nom de l'export.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R8. Les anciens liens de Datalumni

Dépend de la PR #167.

**Étapes** : dans le back-office, ouvrir un membre activé et copier son identifiant Datalumni. Puis ouvrir :
1. http://localhost:8001/profile/&lt;identifiant&gt;
2. la même adresse avec l'identifiant d'un membre **non** activé ;
3. http://localhost:8001/profile/00000000-0000-4000-8000-000000000000 (identifiant inconnu) ;
4. http://localhost:8001/directory ;
5. la même adresse qu'en 1, après s'être déconnecté.

**Attendu** :
1. La fiche du membre sur le nouveau site.
2. et 3. L'annuaire : on ne révèle pas si le compte existe.
4. L'annuaire.
5. La page de connexion : une fiche reste réservée aux membres.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

### R9. Les référentiels dans le back-office

**Étapes** : dans le back-office, rubrique **Référentiels** :
1. ouvrir **Secteurs**, puis **Types de contrat** ;
2. ouvrir un site, par exemple « ENC Bessières » ;
3. ouvrir le diplôme « BTS SIO », puis « Supprimer » ;
4. dans **Tags**, ajouter un tag « Recette », puis le supprimer.

**Attendu** :
1. 26 secteurs et 5 types de contrat, ceux de Datalumni.
2. « Identifiant Datalumni » est affiché, mais ne peut pas être modifié.
3. « Impossible de supprimer diplôme » : des formations l'utilisent. Un diplôme suivi par des membres ne peut pas disparaître.
4. Le tag est créé, puis supprimé : un tag que personne n'utilise peut être retiré.

| Résultat | Note |
|---|---|
| ☐ OK ☐ écart | |

## Ranger

```bash
docker stop alumni-recette
docker compose exec db dropdb -U alumni alumni_blanc
```

Le fichier `exports/` n'est pas versionné : rien n'est à retirer du dépôt.

## Fiche de résultats

À recopier dans l'issue de recette, avec la date et le nom de la personne qui teste. **Seulement des nombres et des OK / écart**, aucune ligne du rapport.

| Scénario | Résultat | Note |
|---|---|---|
| R1. Import sur une base vide | | |
| R2. Bilan | | |
| R3. Rapport sans donnée personnelle | | |
| R4. Relance sans doublon | | |
| R5. Annuaire limité aux comptes activés | | |
| R6. Première connexion | | |
| R7. Membre déjà venu non modifié | | |
| R8. Anciens liens | | |
| R9. Référentiels | | |
