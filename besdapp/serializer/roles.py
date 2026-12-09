# serializers/roles.py
from rest_framework import serializers
from besdapp.models.roles import Roles


class RoleSerializer(serializers.ModelSerializer):
    role = serializers.CharField(source="get_nom_role_display", read_only=True)
    bureau_nom = serializers.CharField(
        source="bureau.nom_bureau", read_only=True, default=None
    )
    bureau_code = serializers.CharField(
        source="bureau.code_bureau", read_only=True, default=None
    )
    cellule_nom = serializers.CharField(
        source="cellule.nom_cellule", read_only=True, default=None
    )
    cellule_code = serializers.CharField(
        source="cellule.code_cellule", read_only=True, default=None
    )
    utilisateur = serializers.SerializerMethodField()

    class Meta:
        model = Roles
        fields = [
            "id",
            "utilisateur",
            "role",
            "bureau",
            "bureau_nom",
            "bureau_code",
            "cellule",
            "cellule_nom",
            "cellule_code",
        ]
        read_only_fields = fields  # tout en lecture seule

    def get_utilisateur(self, obj):
        u = obj.user
        return {"id": u.id, "nom": u.nom, "prenom": u.prenom, "email": u.email}
