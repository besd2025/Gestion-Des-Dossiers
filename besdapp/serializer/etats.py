from rest_framework import serializers
from besdapp.models.authentification import CustomUser
from besdapp.models.etats import EtatAvancement
from besdapp.models.bureau import Bureau


class EtatAvancementSerializer(serializers.ModelSerializer):
    auteur = serializers.SerializerMethodField()
    utilisateur_courant = serializers.SerializerMethodField()
    etats_precedents = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = EtatAvancement
        fields = [
            "id",
            "dossier",
            "etats_precedents",
            "auteur",
            "utilisateur_courant",
            "status",
            "is_active",
            "is_seen_at",
            "created_at",
        ]

        read_only_fields = fields

    def get_auteur(self, obj):
        if not obj.auteur:
            return None

        return {
            "id": obj.auteur.id,
            "nom": obj.auteur.nom,
            "prenom": obj.auteur.prenom,
            "email": obj.auteur.email,
        }

    def get_utilisateur_courant(self, obj):
        if not obj.utilisateur_courant:
            return None

        user = obj.utilisateur_courant

        return {
            "id": user.id,
            "nom": user.nom,
            "prenom": user.prenom,
            "email": user.email,
            "is_active": user.is_active,
        }


class AffecterSerializer(serializers.Serializer):
    destinataire = serializers.PrimaryKeyRelatedField(
        queryset=CustomUser.objects.filter(is_active=True), required=False
    )
    bureau = serializers.PrimaryKeyRelatedField(
        queryset=Bureau.objects.all(), required=False
    )

    def validate(self, attrs):
        if bool(attrs.get("destinataire")) == bool(attrs.get("bureau")):
            raise serializers.ValidationError(
                "Indiquez soit 'destinataire' (utilisateur), soit 'bureau', pas les deux."
            )
        return attrs


class ChangerEtatSerializer(AffecterSerializer):
    status = serializers.ChoiceField(choices=EtatAvancement.Status.choices)

    def validate(self, attrs):
        if attrs["status"] == EtatAvancement.Status.AFFECTE:
            return super().validate(attrs)
        return attrs
