# serializers/cellule.py
from rest_framework import serializers
from besdapp.models.bureau import Bureau
from besdapp.models.cellule import Cellule
from .bureau import BureauSerializer


class CelluleSerializer(serializers.ModelSerializer):
    # lecture : objet bureau complet
    bureau = BureauSerializer(read_only=True)
    # écriture : on envoie seulement l'id
    bureau_id = serializers.PrimaryKeyRelatedField(
        queryset=Bureau.objects.all(), source="bureau", write_only=True
    )

    class Meta:
        model = Cellule
        fields = ["id", "nom_cellule", "code_cellule", "bureau", "bureau_id"]
