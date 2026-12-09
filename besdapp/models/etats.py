from django.conf import settings
from django.db import models
from .timestamp import TimeStamps
from .soft_delete import SoftDeleteModel
from .dossier import Dossier


class EtatAvancement(SoftDeleteModel, TimeStamps, models.Model):

    class Status(models.TextChoices):
        CREE = "CREE", "Créé"
        AFFECTE = "AFFECTE", "Affecté"
        RECU = "RECU", "Reçu"
        EN_TRAITEMENT = "EN_TRAITEMENT", "En traitement"
        TRAITE = "TRAITE", "Traité"
        EN_VALIDATION = "EN_VALIDATION", "En validation"
        VALIDE = "VALIDE", "Validé"
        REJETE = "REJETE", "Rejeté"
        RETOURNE = "RETOURNE", "Retourné"
        ARCHIVE = "ARCHIVE", "Archivé"

    TRANSITIONS = {
        Status.CREE: [Status.AFFECTE, Status.EN_TRAITEMENT, Status.RETOURNE],
        Status.AFFECTE: [Status.RECU],
        Status.RECU: [Status.EN_TRAITEMENT, Status.AFFECTE, Status.RETOURNE],
        Status.EN_TRAITEMENT: [Status.TRAITE, Status.AFFECTE, Status.RETOURNE],
        Status.TRAITE: [Status.EN_VALIDATION, Status.ARCHIVE],
        Status.EN_VALIDATION: [Status.VALIDE, Status.REJETE],
        Status.REJETE: [Status.EN_TRAITEMENT],
        Status.RETOURNE: [Status.RECU, Status.AFFECTE],
        Status.VALIDE: [Status.ARCHIVE],
        Status.ARCHIVE: [],
    }

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="etats")
    etats_precedents = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="etats_suivants",
    )

    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="actions_dossiers",
    )

    utilisateur_courant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dossiers_assignes",
    )

    status = models.CharField(
        max_length=30, choices=Status.choices, default=Status.CREE
    )
    is_active = models.BooleanField(default=True)

    is_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["dossier"],
                condition=models.Q(is_active=True),
                name="un_seul_etat_actif_par_dossier",
            )
        ]
        indexes = [
            models.Index(fields=["utilisateur_courant", "is_active"]),
            models.Index(fields=["dossier", "is_active"]),
        ]

    def __str__(self):
        return f"{self.dossier.reference} - {self.status}"

    def peut_passer_a(self, nouveau_statut):
        return nouveau_statut in self.TRANSITIONS.get(self.status, [])
