# roles.py
from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
from .timestamp import TimeStamps
from .soft_delete import SoftDeleteModel
from .bureau import Bureau
from .cellule import (
    Cellule,
)


class Roles(TimeStamps, SoftDeleteModel, models.Model):
    SECRETAIRE = "SECRETAIRE"
    CHEF_BUREAU = "CHEF_BUREAU"
    CHEF_ADJOINT_BUREAU = "CHEF_ADJOINT_BUREAU"
    CHEF_CELLULE = "CHEF_CELLULE"
    CHEF_CELLULE_ADJOINT = "CHEF_CELLULE_ADJOINT"
    CONSEILLER = "CONSEILLER"

    ROLE_CHOICES = [
        (SECRETAIRE, "Secrétaire"),
        (CHEF_BUREAU, "Chef Bureau"),
        (CHEF_ADJOINT_BUREAU, "Chef Adjoint Bureau"),
        (CHEF_CELLULE, "Chef Cellule"),
        (CHEF_CELLULE_ADJOINT, "Chef Cellule Adjoint"),
        (CONSEILLER, "Conseiller"),
    ]

    user = models.OneToOneField(
        "besdapp.CustomUser",
        on_delete=models.CASCADE,
        related_name="user_role",
        related_query_name="user_role",
    )
    nom_role = models.CharField(max_length=50, choices=ROLE_CHOICES, default=CONSEILLER)

    bureau = models.ForeignKey(
        Bureau, null=True, blank=True, on_delete=models.PROTECT, related_name="roles"
    )
    cellule = models.ForeignKey(
        Cellule, null=True, blank=True, on_delete=models.PROTECT, related_name="roles"
    )
    created_by = models.ForeignKey(
        "besdapp.CustomUser",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="roles_crees",
    )

    # Affectation des contraintes pour les rôles

    class Meta:
        constraints = [
            # Chefs de bureau : bureau, pas de cellule
            models.CheckConstraint(
                name="chef_bureau_avec_bureau_sans_cellule",
                check=~Q(nom_role__in=["CHEF_BUREAU", "CHEF_ADJOINT_BUREAU"])
                | (Q(bureau__isnull=False) & Q(cellule__isnull=True)),
            ),
            # Chefs de cellule : bureau ET cellule
            models.CheckConstraint(
                name="chef_cellule_avec_bureau_et_cellule",
                check=~Q(nom_role__in=["CHEF_CELLULE", "CHEF_CELLULE_ADJOINT"])
                | (Q(bureau__isnull=False) & Q(cellule__isnull=False)),
            ),
            # Conseiller : bureau obligatoire, cellule optionnelle (attache ou hors cellule)
            models.CheckConstraint(
                name="conseiller_avec_bureau",
                check=~Q(nom_role="CONSEILLER") | Q(bureau__isnull=False),
            ),
            # Secrétaire : ni bureau ni cellule et il est un et un seul
            models.UniqueConstraint(
                fields=["nom_role"],
                name="un_seul_secretaire",
                condition=Q(nom_role="SECRETAIRE", is_deleted=False),
            ),
            # Un seul chef par bureau
            models.UniqueConstraint(
                fields=["bureau"],
                name="un_chef_par_bureau",
                condition=Q(nom_role="CHEF_BUREAU", is_deleted=False),
            ),
            models.UniqueConstraint(
                fields=["bureau"],
                name="un_adjoint_par_bureau",
                condition=Q(nom_role="CHEF_ADJOINT_BUREAU", is_deleted=False),
            ),
            models.UniqueConstraint(
                fields=["cellule"],
                name="un_chef_par_cellule",
                condition=Q(nom_role="CHEF_CELLULE", is_deleted=False),
            ),
            models.UniqueConstraint(
                fields=["cellule"],
                name="un_adjoint_par_cellule",
                condition=Q(nom_role="CHEF_CELLULE_ADJOINT", is_deleted=False),
            ),
        ]

    def clean(self):
        # Verifier si la cellule appartient au bureau
        if self.cellule_id:
            if self.bureau_id and self.cellule.bureau_id != self.bureau_id:
                raise ValidationError("La cellule n'appartient pas à ce bureau.")
            self.bureau = self.cellule.bureau

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
