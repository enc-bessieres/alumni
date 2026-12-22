from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from images.outils import verifier_taille

# Seule une adresse de profil LinkedIn est acceptée : https://www.linkedin.com/in/prenom-nom/.
# Le lien s'affiche sur la fiche : on refuse tout autre site (et donc « javascript: »).
valider_linkedin = RegexValidator(
    r"^https://([a-z]{2,3}\.)?linkedin\.com/in/[A-Za-z0-9_%-]+/?$",
    "Indiquez l'adresse de votre profil, par exemple https://www.linkedin.com/in/prenom-nom/",
)


class MembreManager(BaseUserManager):
    """Crée les comptes : on se connecte avec son e-mail, sans identifiant."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        """
        Toute l'adresse en minuscules, sans espaces autour : Ines.Martin@Exemple.test et
        ines.martin@exemple.test sont la même personne. (Django ne met en minuscules que le
        domaine, après le @.)
        """
        return (email or "").strip().lower()

    def get_by_natural_key(self, email):
        # Utilisé par Django à la connexion : on retrouve le membre quelle que soit la casse saisie.
        return self.get(email__iexact=email)

    def create_user(self, email, password=None, **champs):
        if not email:
            raise ValueError("Un membre a forcément une adresse e-mail.")
        membre = self.model(email=self.normalize_email(email), **champs)
        membre.set_password(password)  # hache le mot de passe (pbkdf2_sha256) ; None = inutilisable
        membre.save(using=self._db)
        return membre

    def create_superuser(self, email, password=None, **champs):
        champs.update(
            is_staff=True,
            is_superuser=True,
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        champs.setdefault("categorie", Membre.Categorie.ADMINISTRATIF)
        return self.create_user(email, password, **champs)


class Membre(AbstractBaseUser, PermissionsMixin):
    """
    Toute personne inscrite, quelle que soit sa catégorie. C'est aussi le compte de connexion
    de Django (AUTH_USER_MODEL) : AbstractBaseUser apporte le mot de passe haché et la date de
    dernière connexion, PermissionsMixin les groupes et les permissions.
    """

    class Civilite(models.TextChoices):
        MADAME = "madame", "Madame"
        MONSIEUR = "monsieur", "Monsieur"

    class Categorie(models.TextChoices):
        ALUMNI = "alumni", "Alumni"
        ETUDIANT = "etudiant", "Étudiant"
        ENSEIGNANT = "enseignant", "Enseignant"
        ADMINISTRATIF = "administratif", "Équipe administrative"
        CANDIDAT = "candidat", "Candidat"
        RECRUTEUR = "recruteur", "Recruteur"

    class StatutInscription(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        VALIDEE = "validee", "Validée"
        REFUSEE = "refusee", "Refusée"

    # Identité
    civilite = models.CharField("civilité", max_length=10, choices=Civilite.choices, blank=True)
    prenom = models.CharField("prénom", max_length=150)
    nom = models.CharField("nom", max_length=150)
    nom_de_naissance = models.CharField("nom de naissance", max_length=150, blank=True)
    email = models.EmailField("e-mail", unique=True)

    categorie = models.CharField("catégorie", max_length=20, choices=Categorie.choices)
    statut_inscription = models.CharField(
        "statut de l'inscription",
        max_length=20,
        choices=StatutInscription.choices,
        default=StatutInscription.EN_ATTENTE,
    )
    # La preuve que le membre a accepté les CGU de l'ENC : à l'inscription, ou à sa première
    # connexion pour un compte importé (l'export Datalumni n'a pas cette date :
    # docs/migration/export-reel.md). Vide tant qu'il ne les a pas acceptées.
    cgu_acceptees_le = models.DateTimeField(
        "CGU acceptées le", null=True, blank=True, editable=False
    )

    # Visible par défaut, comme chez Datalumni (décision docs/decisions/0004) : le membre peut se
    # retirer de l'annuaire dans Paramètres. L'annuaire montre son nom, sa catégorie et ses
    # diplômes, jamais son e-mail (qui reste privé par défaut : email_visible).
    # Le membre a fermé la carte « Vos premiers pas » de l'accueil (accueil/premiers_pas.py).
    premiers_pas_masques = models.BooleanField(
        "premiers pas masqués", default=False, editable=False
    )
    visible_dans_annuaire = models.BooleanField(
        "visible dans l'annuaire",
        default=True,
        help_text=(
            "Choisi par le membre : nom, catégorie et diplômes visibles des membres validés."
        ),
    )

    # Sa situation, sur son profil et sa fiche. Mêmes informations que l'export Datalumni
    # (location, business_sector, job_search : docs/migration/ecarts-datalumni.md, § 1),
    # pour que l'import les reprenne au lieu de les perdre à la bascule.
    localisation = models.CharField(
        "localisation", max_length=100, blank=True, help_text="Ville ou pays."
    )
    secteur = models.ForeignKey(
        "referentiels.Secteur",
        verbose_name="secteur d'activité",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="membres",
    )
    recherche_opportunite = models.BooleanField(
        "en recherche d'opportunité",
        default=False,
        help_text="Choisi par le membre : un emploi, un stage ou une alternance.",
    )
    # visibility_recruiters de Datalumni, gardé pour ne pas le perdre à la bascule. Ce qu'il
    # change pour les recruteurs (annuaire, fiches, accueil, mentorat, messagerie) reste à
    # décider : il n'est donc pas encore dans les Paramètres. Désactivé par défaut, comme l'e-mail.
    visible_recruteurs = models.BooleanField(
        "visible des recruteurs",
        default=False,
        help_text="Repris de Datalumni. La règle d'affichage pour les recruteurs reste à décider.",
    )

    # La fiche du membre : chaque information de contact est montrée seulement s'il l'a choisi.
    email_visible = models.BooleanField(
        "e-mail visible sur ma fiche",
        default=False,
        help_text="Choisi par le membre : son adresse e-mail apparaît sur sa fiche.",
    )
    linkedin = models.URLField(
        "profil LinkedIn",
        blank=True,
        validators=[valider_linkedin],
        help_text="Choisi par le membre : un lien vers son profil apparaît sur sa fiche.",
    )
    photo = models.ImageField(
        "photo",
        upload_to="photos/",
        blank=True,
        validators=[verifier_taille],
        help_text="Choisie par le membre : elle remplace ses initiales pour les membres connectés.",
    )

    # Identifiant (UUID) chez Datalumni : import rejouable sans doublon, anciens liens redirigés.
    legacy_id = models.UUIDField(
        "identifiant Datalumni", null=True, blank=True, unique=True, editable=False
    )
    # Une valeur par défaut, et non auto_now_add : l'import pourra reprendre la date Datalumni.
    cree_le = models.DateTimeField("créé le", default=timezone.now)
    # La date de dernière connexion est le champ last_login d'AbstractBaseUser : Django le met
    # à jour à chaque connexion et s'en sert pour périmer les liens « mot de passe oublié ».

    # Première connexion après la bascule (#85, accord avec Luc sur #84). Faux pour un compte
    # importé de Datalumni et jamais activé là-bas (account_status = False) : il reste hors de
    # l'annuaire et des fiches, quel que soit visible_dans_annuaire, jusqu'à ce que son titulaire
    # définisse son mot de passe par le lien reçu par e-mail. Vrai pour tous les autres comptes.
    # Ce n'est pas is_active : un compte inactif ne peut ni se connecter ni recevoir ce lien.
    # Le résumé de la semaine par e-mail : envoyé par défaut, le membre l'arrête dans Paramètres.
    resume_hebdo = models.BooleanField("résumé de la semaine par e-mail", default=True)
    messages_de_l_ecole = models.BooleanField("messages de l'école par e-mail", default=True)
    resume_envoye_le = models.DateTimeField("dernier résumé envoyé le", null=True, blank=True)
    compte_active = models.BooleanField(
        "compte activé",
        default=True,
        help_text=(
            "Faux pour un compte importé de Datalumni dont le titulaire n'a pas encore défini "
            "son mot de passe. Il passe à vrai à sa première connexion."
        ),
    )

    # Utilisés par Django : compte actif, accès au back-office.
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès au back-office", default=False)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["prenom", "nom"]

    objects = MembreManager()

    class Meta:
        verbose_name = "membre"
        ordering = ["nom", "prenom"]
        constraints = [
            # Filet de sécurité dans la base : même un import qui contourne save() (bulk_create)
            # ne peut pas créer deux comptes dont les e-mails ne diffèrent que par la casse.
            models.UniqueConstraint(Lower("email"), name="membre_email_unique_sans_casse"),
        ]
        # Permissions propres au projet, regroupées par rôle dans membres/droits.py
        permissions = [
            ("valider_inscription", "Peut valider ou refuser une inscription"),
            (
                "gerer_les_droits",
                "Peut modifier les groupes, l'accès au back-office, l'e-mail et le mot de passe "
                "des comptes",
            ),
        ]

    def __str__(self):
        return f"{self.prenom} {self.nom}"

    def get_full_name(self):
        return str(self)

    def get_short_name(self):
        return self.prenom

    def clean(self):
        # Avant la vérification d'unicité des formulaires (back-office, inscription).
        super().clean()
        self.email = self.__class__.objects.normalize_email(self.email)

    def save(self, *args, **kwargs):
        # À chaque enregistrement, d'où qu'il vienne : formulaire, import, shell.
        self.email = self.__class__.objects.normalize_email(self.email)
        super().save(*args, **kwargs)


class DemandeAdresse(models.Model):
    """
    « Je n'ai plus accès à cette adresse » (#153) : un ancien membre dont l'adresse ne marche
    plus (adresse de l'école fermée, boîte abandonnée) demande à l'équipe de la changer.

    Le membre ne change jamais son adresse lui-même : changer l'adresse d'un compte, c'est
    pouvoir le prendre. Un administrateur vérifie l'identité, puis change l'adresse depuis le
    back-office (deuxième PR de #153).

    RGPD : la demande contient des données personnelles. Durée de conservation des demandes
    traitées : À COMPLÉTER avec le DPO (#81).
    """

    class Statut(models.TextChoices):
        A_TRAITER = "a_traiter", "À traiter"
        TRAITEE = "traitee", "Traitée"
        REFUSEE = "refusee", "Refusée"

    prenom = models.CharField("prénom", max_length=150)
    nom = models.CharField("nom", max_length=150)
    nom_de_naissance = models.CharField("nom de naissance", max_length=150, blank=True)
    promo = models.PositiveSmallIntegerField("promo", null=True, blank=True)
    diplome = models.CharField("diplôme", max_length=200, blank=True)
    ancienne_adresse = models.EmailField("ancienne adresse")
    nouvelle_adresse = models.EmailField("nouvelle adresse")
    message = models.TextField("message", blank=True)
    # Le compte de l'ancienne adresse, s'il existe : une aide pour l'administrateur, jamais
    # une preuve (n'importe qui peut taper l'adresse d'un autre).
    membre = models.ForeignKey(
        Membre,
        verbose_name="compte de l'ancienne adresse",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="demandes_d_adresse",
    )
    statut = models.CharField(
        "statut", max_length=10, choices=Statut.choices, default=Statut.A_TRAITER
    )
    cree_le = models.DateTimeField("reçue le", auto_now_add=True)

    class Meta:
        verbose_name = "demande de changement d'adresse"
        verbose_name_plural = "demandes de changement d'adresse"
        ordering = ["cree_le"]  # la plus ancienne d'abord

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.ancienne_adresse})"


def annee_maximum():
    """Une date de fin peut être prévue l'an prochain (contrat qui se termine), pas au-delà."""
    return timezone.now().year + 1


class Experience(models.Model):
    """
    Une ligne du parcours d'un membre (#59) : un poste dans une organisation, d'une année à une
    autre. Mêmes champs que les expériences de l'export Datalumni : l'import pourra les reprendre.
    """

    membre = models.ForeignKey(
        Membre, on_delete=models.CASCADE, related_name="experiences", verbose_name="membre"
    )
    intitule = models.CharField("poste", max_length=150)
    organisation = models.CharField("entreprise ou organisation", max_length=150)
    # Facultatif : la page de l'entreprise range les membres en poste par service.
    service = models.CharField(
        "service ou département",
        max_length=100,
        blank=True,
        help_text="Facultatif. Exemple : Comptabilité, Ressources humaines.",
    )
    secteur = models.CharField("secteur", max_length=100, blank=True)
    lieu = models.CharField("ville", max_length=100, blank=True)
    # Vide seulement pour le poste actuel repris de Datalumni, qui ne donne pas l'année (#214) :
    # le profil la demande pour toute nouvelle ligne (ExperienceForm).
    debut = models.PositiveSmallIntegerField(
        "année de début", null=True, blank=True, validators=[MinValueValidator(1950)]
    )
    # Vide : c'est le poste actuel.
    fin = models.PositiveSmallIntegerField(
        "année de fin", null=True, blank=True, help_text="Laissez vide pour le poste actuel."
    )

    class Meta:
        verbose_name = "expérience"
        # Le poste actuel d'abord (fin vide), puis du plus récent au plus ancien.
        ordering = [models.F("fin").desc(nulls_first=True), "-debut"]

    def __str__(self):
        return f"{self.intitule} — {self.organisation}"

    @property
    def poste_actuel(self):
        return self.fin is None

    def clean(self):
        super().clean()
        if self.debut and self.debut > timezone.now().year:
            raise ValidationError({"debut": "L'année de début ne peut pas être dans le futur."})
        if self.fin is not None:
            if self.fin > annee_maximum():
                raise ValidationError({"fin": "L'année de fin est trop loin dans le futur."})
            if self.debut and self.fin < self.debut:
                raise ValidationError({"fin": "L'année de fin est avant l'année de début."})


class CompteSupprime(models.Model):
    """
    L'identifiant Datalumni d'un membre qui a supprimé son compte : rien d'autre. Sans lui, un
    nouvel import de l'annuaire Datalumni recréerait le compte que le membre vient de supprimer.
    """

    legacy_id = models.UUIDField("identifiant Datalumni", unique=True)
    supprime_le = models.DateTimeField("supprimé le", auto_now_add=True)

    class Meta:
        verbose_name = "compte supprimé"
        verbose_name_plural = "comptes supprimés"

    def __str__(self):
        return f"Compte supprimé le {self.supprime_le:%d/%m/%Y}"
