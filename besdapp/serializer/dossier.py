# Si ton fichier s'appelle Dossier.py et la classe dedans s'appelle Dossier :
from besdapp.models import Dossier, Document, EtatAvancement
from rest_framework import serializers
from besdapp.serializer.authentification import CustomUserSerializer
from besdapp.serializer.etats import EtatAvancementSerializer
from rest_framework import serializers


def _etat_actif(obj):
    actifs = getattr(obj, "etats_actifs", None)
    if actifs is not None:
        return actifs[0] if actifs else None
    return obj.etats.filter(is_active=True).first()


class DossierSerializer(serializers.ModelSerializer):
    utilisateur_courant = serializers.SerializerMethodField()
    est_assigne = serializers.SerializerMethodField()
    etat = serializers.SerializerMethodField()

    class Meta:
        model = Dossier
        fields = [
            "id",
            "reference",
            "objet",
            "date_transmission_origine",
            "date_reception_cabinet",
            "date_reception_bureau",
            "instruction_cabinet",
            "representant_origine",
            "institution_origine",
            "premiere_page",
            "niveau_priorite",
            "enregistre_par",
            "date_remise_dossier",
            "utilisateur_courant",
            "est_assigne",
            "etat",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "enregistre_par",
            "created_at",
        ]

    def get_utilisateur_courant(self, obj):
        etat = _etat_actif(obj)
        user = etat.utilisateur_courant if etat else None
        if not user:
            return None
        return {
            "id": user.id,
            "nom": user.nom,
            "prenom": user.prenom,
            "email": user.email,
            "is_active": user.is_active,
            "role": getattr(etat, "role", None),
            "bureau_cellule": getattr(etat, "bureau_cellule", None),
            "bureau_name": getattr(etat, "bureau_name", None),
        }

    def get_est_assigne(self, obj):
        etat = _etat_actif(obj)
        return bool(etat and etat.status != EtatAvancement.Status.CREE)

    def get_etat(self, obj):
        etat = _etat_actif(obj)
        return EtatAvancementSerializer(etat).data if etat else None


# class ObservationSerializer(serializers.ModelSerializer):
#     role_name = serializers.SerializerMethodField()
#     user_full_name = serializers.SerializerMethodField()
#     date_action = serializers.SerializerMethodField()
#     observation = serializers.CharField(source="comment")

#     class Meta:
#         model = EtatAvancement
#         fields = [
#             "role_name",
#             "user_full_name",
#             "date_action",
#             "observation",
#         ]

#     def get_user_full_name(self, obj):
#         if obj.user_actual:
#             return f"{obj.user_actual.prenom} {obj.user_actual.nom}"
#         return "Utilisateur inconnu"

#     def get_role_name(self, obj):
#         if obj.user_actual and hasattr(obj.user_actual, "user_role"):
#             return obj.user_actual.user_role.get_nom_role_display()
#         return None

#     def get_date_action(self, obj):
#         return obj.created_at.strftime("%d/%m/%Y à %H:%M")


# class DossierActivitySerializer(serializers.ModelSerializer):
#     action = serializers.SerializerMethodField()
#     user_full_name = serializers.SerializerMethodField()
#     role_name = serializers.SerializerMethodField()
#     date_action = serializers.SerializerMethodField()

#     class Meta:
#         model = EtatAvancement
#         fields = [
#             "action",
#             "user_full_name",
#             "role_name",
#             "date_action",
#         ]

#     def get_action(self, obj):
#         mapping = {
#             "ASSIGN": "Dossier transféré",
#             "IN_PROCESSING": "Dossier reçu",
#             "PROCESSED": "Dossier traité",
#             "VALIDATED": "Dossier validé",
#             "REJECT": "Dossier rejeté",
#             "RETURN": "Dossier retourné",
#             "IN_VALIDATION": "En validation",
#             "ARCHIVED": "Dossier archivé",
#         }
#         return mapping.get(obj.status, "Action inconnue")

#     def get_user_full_name(self, obj):
#         if obj.user_actual:
#             return f"{obj.user_actual.prenom} {obj.user_actual.nom}"
#         return "Utilisateur inconnu"

#     def get_role_name(self, obj):
#         if obj.user_actual and hasattr(obj.user_actual, "user_role"):
#             return obj.user_actual.user_role.get_nom_role_display()
#         return None

#     def get_date_action(self, obj):
#         return obj.created_at.strftime("Le %d/%m/%Y à %H:%M")


# class DossierDocumentsSerializer(serializers.ModelSerializer):
#     documents = serializers.SerializerMethodField()
#     fichier_depart = serializers.FileField(
#         source="fichier"
#     )  # fichier initial du dossier

#     class Meta:
#         model = Dossier
#         fields = [
#             "id",
#             "reference",
#             "objet",
#             "fichier_depart",
#             "documents",
#             "niveau_priorite",
#             "date_creation",
#             "date_fin",
#         ]

#     def get_documents(self, obj):
#         """
#         Récupère tous les documents liés à ce dossier via les états.
#         """
#         all_documents = []

#         # Tous les états liés au dossier
#         etats = EtatAvancement.objects.filter(dossier=obj)

#         for etat in etats:
#             # Tous les documents liés à cet état
#             docs = Document.objects.filter(state=etat)
#             for doc in docs:
#                 all_documents.append(
#                     {
#                         "id": doc.id,
#                         "fichier": doc.fichier.url if doc.fichier else None,
#                         "etat_id": etat.id,
#                         "etat_status": etat.status,
#                         "created_at": doc.created_at,
#                         "updated_at": doc.updated_at,
#                     }
#                 )

#         return all_documents
