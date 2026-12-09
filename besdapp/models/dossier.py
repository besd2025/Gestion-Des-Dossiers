from django.db import models
from django.conf import settings
from .timestamp import TimeStamps
from .soft_delete import SoftDeleteModel


class Dossier(SoftDeleteModel, TimeStamps, models.Model):

    class NiveauPriorite(models.TextChoices):
        NORMALE = "NORMALE", "Normale"
        URGENTE = "URGENTE", "Urgente"
        CONFIDENTIEL = "CONFIDENTIEL", "Confidentiel"

    class InstructionCabinet(models.TextChoices):
        ANALYSE = "ANALYSE", "Pour analyse"
        ACTION = "ACTION", "Pour action"
        TRAITEMENT = "TRAITEMENT", "Pour traitement"
        CLASSEMENT = "CLASSEMENT", "Pour classement"
        INFORMATION = "INFORMATION", "Pour information"
        SUIVI = "SUIVI", "Pour suivi"
        AUTRE = "AUTRE", "Autre"

    reference = models.CharField(max_length=255, unique=True)
    objet = models.TextField()

    date_transmission_origine = models.DateField(
        verbose_name="Date de transmission par l'institution d'origine",
        null=True,
        blank=True,
    )
    date_reception_cabinet = models.DateField(
        verbose_name="Date de réception au cabinet", null=True, blank=True
    )
    date_reception_bureau = models.DateField(
        verbose_name="Date de réception au bureau/secrétariat", null=True, blank=True
    )

    instruction_cabinet = models.CharField(
        max_length=50, choices=InstructionCabinet.choices, null=True, blank=True
    )

    representant_origine = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="Représentant de l'institution d'origine",
    )
    institution_origine = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Institution d'origine"
    )

    premiere_page = models.FileField(
        upload_to="dossiers/premieres_pages/%Y/%m/",
        verbose_name="Première page numérisée",
        null=True,
        blank=True,
    )

    niveau_priorite = models.CharField(
        max_length=20, choices=NiveauPriorite.choices, default=NiveauPriorite.NORMALE
    )
    enregistre_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="dossiers_enregistres",
        null=True,
        blank=True,
    )
    date_remise_dossier = models.DateField(
        verbose_name="Date de remise du dossier", null=True, blank=True
    )

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["reference"]),
            models.Index(fields=["date_reception_bureau"]),
        ]

    def __str__(self):
        return self.reference

    def clean(self):
        from django.core.exceptions import ValidationError

        errors = {}

        if self.date_transmission_origine and self.date_reception_cabinet:
            if self.date_reception_cabinet < self.date_transmission_origine:
                errors["date_reception_cabinet"] = (
                    "La réception au cabinet ne peut précéder la transmission."
                )
        if self.date_reception_cabinet and self.date_reception_bureau:
            if self.date_reception_bureau < self.date_reception_cabinet:
                errors["date_reception_bureau"] = (
                    "La réception au bureau ne peut précéder celle du cabinet."
                )

        if errors:
            raise ValidationError(errors)
