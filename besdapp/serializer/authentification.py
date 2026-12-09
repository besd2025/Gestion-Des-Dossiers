# besdapp/serializer/authentification.py
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from besdapp.models.authentification import CustomUser
from besdapp.models.bureau import Bureau
from besdapp.models.cellule import Cellule
from besdapp.models.roles import Roles
from besdapp.permissions import CREATION_RULES, get_role

ROLES_CELLULE = (Roles.CHEF_CELLULE, Roles.CHEF_CELLULE_ADJOINT, Roles.CONSEILLER)


# --- JWT PERSONNALISÉ ---
class MyTokenObtainPairSerializer(TokenObtainPairSerializer):

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Informations d'identité
        token["nom"] = user.nom
        token["prenom"] = user.prenom
        token["email"] = user.email

        # Informations de rôle et de rattachement
        try:
            role = user.user_role
            token["role"] = role.nom_role
            token["nom_bureau"] = role.bureau.nom_bureau if role.bureau else None
            token["nom_cellule"] = role.cellule.nom_cellule if role.cellule else None
            token["bureau_id"] = role.bureau_id
            token["cellule_id"] = role.cellule_id

        except ObjectDoesNotExist:
            token["role"] = None
            token["nom_bureau"] = None
            token["nom_cellule"] = None
            token["bureau_id"] = None
            token["cellule_id"] = None

        return token


# --- AFFICHAGE ---
class CustomUserSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    nom_bureau = serializers.SerializerMethodField()
    nom_cellule = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = [
            "id",
            "nom",
            "prenom",
            "email",
            "role",
            "nom_cellule",
            "nom_bureau",
            "created_by",
            "created_at",
            "is_active",
        ]

    def _role(self, obj):
        try:
            return obj.user_role
        except ObjectDoesNotExist:
            return None

    def get_role(self, obj):
        r = self._role(obj)
        return r.nom_role if r else None

    def get_nom_bureau(self, obj):
        r = self._role(obj)
        return r.bureau.nom_bureau if r and r.bureau else None

    def get_created_by(self, obj):
        r = self._role(obj)
        c = r.created_by if r else None
        if c is None:
            return None

        if c.is_superuser:
            return {"role": "ADMINSTRATEUR"}

        try:
            role_createur = c.user_role.get_nom_role_display()
        except ObjectDoesNotExist:
            role_createur = None

        return {"role": role_createur}

    def get_nom_cellule(self, obj):
        r = self._role(obj)
        return r.cellule.nom_cellule if r and r.cellule else None


# ---  CRÉATION D'UN MEMBRE ---
class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    nom_role = serializers.ChoiceField(choices=Roles.ROLE_CHOICES, write_only=True)
    cellule_code = serializers.CharField(
        write_only=True, required=False, allow_null=True
    )
    # utile seulement quand un superuser crée le premier chef de bureau
    bureau_code = serializers.CharField(
        write_only=True, required=False, allow_null=True
    )

    class Meta:
        model = CustomUser
        fields = [
            "email",
            "password",
            "nom",
            "prenom",
            "nom_role",
            "cellule_code",
            "bureau_code",
        ]
        extra_kwargs = {"password": {"write_only": True}}

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, data):
        createur = self.context["request"].user
        nom_role = data["nom_role"]
        cellule_code = data.get("cellule_code")

        try:
            role_createur = createur.user_role
        except ObjectDoesNotExist:
            role_createur = None

        # Cas du superuser : il ne crée que des chefs de bureau et des secreatiares
        if role_createur is None:
            if not createur.is_superuser or nom_role not in (
                Roles.CHEF_BUREAU,
                Roles.SECRETAIRE,
            ):
                raise serializers.ValidationError("Vous ne pouvez pas créer ce rôle.")

            if nom_role == Roles.SECRETAIRE:
                data["_bureau"], data["_cellule"] = None, None
                return data

            bureau = Bureau.objects.filter(code_bureau=data.get("bureau_code")).first()
            if not bureau:
                raise serializers.ValidationError(
                    {"bureau_code": "Bureau introuvable."}
                )
            data["_bureau"], data["_cellule"] = bureau, None
            return data

        # Cas du chef / adjoint de bureau
        if nom_role not in CREATION_RULES.get(role_createur.nom_role, set()):
            raise serializers.ValidationError("Vous ne pouvez pas créer ce rôle.")

        bureau = role_createur.bureau
        cellule = None

        if nom_role == Roles.SECRETAIRE:
            bureau = None
        elif nom_role in (
            Roles.CHEF_CELLULE,
            Roles.CHEF_CELLULE_ADJOINT,
            Roles.CONSEILLER,
        ):
            if cellule_code:
                cellule = Cellule.objects.filter(
                    code_cellule=cellule_code, bureau=bureau
                ).first()
                if not cellule:
                    raise serializers.ValidationError(
                        {"cellule_code": "Cellule introuvable dans votre bureau."}
                    )
            elif nom_role != Roles.CONSEILLER:
                raise serializers.ValidationError(
                    {"cellule_code": "Une cellule est requise pour ce rôle."}
                )

        data["_bureau"], data["_cellule"] = bureau, cellule
        return data

    def create(self, validated_data):
        for champ in ("cellule_code", "bureau_code"):
            validated_data.pop(champ, None)
        nom_role = validated_data.pop("nom_role")
        bureau = validated_data.pop("_bureau")
        cellule = validated_data.pop("_cellule")

        with transaction.atomic():
            user = CustomUser.objects.create_user(**validated_data)
            Roles.objects.create(
                user=user,
                nom_role=nom_role,
                bureau=bureau,
                cellule=cellule,
                created_by=self.context["request"].user,
            )
        return user


# --- CHANGEMENT DE MOT DE PASSE UNE FOIS OUBLIE ---
class AdminSetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_password(self, value):
        if not value:
            raise serializers.ValidationError("Le mot de passe ne peut pas être vide.")

        cible = self.context.get("cible")
        validate_password(value, cible)

        return value


# --- MODIFICATION DE L'UTILISATEUR ---
class UserUpdateSerializer(serializers.ModelSerializer):
    nom_role = serializers.ChoiceField(choices=Roles.ROLE_CHOICES, required=False)
    cellule_code = serializers.CharField(required=False, allow_null=True)

    class Meta:
        model = CustomUser
        fields = ["nom", "prenom", "email", "nom_role", "cellule_code"]

    def validate_email(self, value):
        value = value.strip().lower()
        if (
            CustomUser.objects.filter(email__iexact=value)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise serializers.ValidationError("Cet email est déjà utilisé.")
        return value

    def validate(self, data):
        role = self.instance.user_role
        acteur = self.context["request"].user

        # Rôle actuel non modifiable pour ces postes
        if "nom_role" in data and role.nom_role in (
            Roles.CHEF_BUREAU,
            Roles.CHEF_ADJOINT_BUREAU,
            Roles.SECRETAIRE,
        ):
            raise serializers.ValidationError(
                {"nom_role": "Le rôle de ce membre ne peut pas être modifié."}
            )

        nouveau_role = data.get("nom_role", role.nom_role)

        if "nom_role" in data:
            r_acteur = get_role(acteur)
            autorises = (
                CREATION_RULES.get(r_acteur.nom_role, set()) if r_acteur else set()
            )
            if not acteur.is_superuser and nouveau_role not in autorises:
                raise serializers.ValidationError(
                    {"nom_role": "Vous ne pouvez pas attribuer ce rôle."}
                )
            if nouveau_role not in ROLES_CELLULE:
                raise serializers.ValidationError(
                    {"nom_role": "Rôle non autorisé pour une modification."}
                )

        # Détermination de la cellule cible
        if "cellule_code" in data:
            code = data["cellule_code"]
            cellule = (
                Cellule.objects.filter(code_cellule=code, bureau=role.bureau).first()
                if code
                else None
            )
            if code and not cellule:
                raise serializers.ValidationError(
                    {"cellule_code": "Cellule introuvable dans ce bureau."}
                )
        else:
            cellule = role.cellule

        if (
            nouveau_role in (Roles.CHEF_CELLULE, Roles.CHEF_CELLULE_ADJOINT)
            and cellule is None
        ):
            raise serializers.ValidationError(
                {"cellule_code": "Une cellule est requise pour ce rôle."}
            )

        # Poste unique par cellule
        if nouveau_role in (Roles.CHEF_CELLULE, Roles.CHEF_CELLULE_ADJOINT):
            pris = (
                Roles.objects.filter(
                    cellule=cellule, nom_role=nouveau_role, is_deleted=False
                )
                .exclude(pk=role.pk)
                .exists()
            )
            if pris:
                raise serializers.ValidationError(
                    {"nom_role": "Ce poste est déjà occupé dans cette cellule."}
                )

        data["_role"], data["_cellule"] = nouveau_role, cellule
        return data

    def update(self, instance, validated_data):
        nouveau_role = validated_data.pop("_role")
        cellule = validated_data.pop("_cellule")
        validated_data.pop("nom_role", None)
        validated_data.pop("cellule_code", None)

        with transaction.atomic():
            for champ, valeur in validated_data.items():
                setattr(instance, champ, valeur)
            instance.save()
            role = instance.user_role
            role.nom_role = nouveau_role
            role.cellule = cellule
            role.save()
        return instance
