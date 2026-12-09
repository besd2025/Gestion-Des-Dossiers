# cellule.py
from django.db import models
from .bureau import Bureau
from .timestamp import TimeStamps
from .soft_delete import SoftDeleteModel


class Cellule(TimeStamps, SoftDeleteModel, models.Model):
    nom_cellule = models.CharField(max_length=255)
    code_cellule = models.CharField(max_length=50, unique=True)
    bureau = models.ForeignKey(
        Bureau, on_delete=models.PROTECT, related_name="cellules"
    )

    def __str__(self):
        return f"Le code de la cellule est: {self.code_cellule} - et son nom est : {self.nom_cellule}"
