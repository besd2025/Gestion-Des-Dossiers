from django.db.models import Q
import logging
from rest_framework.views import APIView
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from besdapp.models.authentification import CustomUser
from besdapp.models.roles import Roles
from besdapp.permissions import EstGestionnaire, get_bureau, peut_gerer
from besdapp.serializer import (
    AdminSetPasswordSerializer,
    CustomUserSerializer,
    MyTokenObtainPairSerializer,
    RegisterSerializer,
)
from rest_framework.exceptions import PermissionDenied
from besdapp.serializer import UserUpdateSerializer

logger = logging.getLogger(__name__)


class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = MyTokenObtainPairSerializer


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")

        if not refresh_token:
            return Response(
                {"detail": "Le refresh token est obligatoire."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response(
                {"detail": "Vous êtes déconnecté avec succès."},
                status=status.HTTP_205_RESET_CONTENT,
            )

        except TokenError:
            return Response(
                {"detail": "Refresh token invalide."},
                status=status.HTTP_400_BAD_REQUEST,
            )


class CustomUserViewSet(viewsets.ModelViewSet):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "user_bureau", "user_cellule"):
            return [IsAuthenticated()]
        return [EstGestionnaire()]

    def get_serializer_class(self):
        if self.action == "create":
            return RegisterSerializer
        if self.action == "partial_update":
            return UserUpdateSerializer
        return CustomUserSerializer

    def _cible(self, request):
        cible = self.get_object()  # 404 si autre bureau
        if not peut_gerer(request.user, cible):
            raise PermissionDenied("Vous n'avez pas autorité sur ce compte.")
        return cible

    # ---POUR EVITER QUE LE CHEF DE BUREAU VOIE LES MEMBRES DES AUTRES BUREAUX ---
    def get_queryset(self):
        qs = CustomUser.objects.filter(user_role__isnull=False).select_related(
            "user_role__bureau", "user_role__cellule"
        )
        user = self.request.user
        if user.is_superuser:
            return qs
        bureau = get_bureau(user)
        if bureau is None:
            return qs.none()
        return qs.filter(user_role__bureau=bureau)

    def _reponse_liste(self, qs):
        """Même format paginé pour toutes les listes."""
        qs = qs.order_by("id")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(
                CustomUserSerializer(page, many=True).data
            )
        return Response(CustomUserSerializer(qs, many=True).data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        # on renvoie le format de consultation (avec rôle, bureau, cellule)
        return Response(CustomUserSerializer(user).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        cible = self._cible(request)
        serializer = UserUpdateSerializer(
            cible, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        logger.info(
            "UPDATE acteur=%s cible=%s champs=%s",
            request.user.email,
            user.email,
            list(request.data.keys()),
        )
        return Response(CustomUserSerializer(user).data)

    def destroy(self, request, *args, **kwargs):
        cible = self._cible(request)
        cible.is_active = False
        cible.is_deleted = True
        cible.save(update_fields=["is_active", "is_deleted"])
        logger.info("DELETE acteur=%s cible=%s", request.user.email, cible.email)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _qs_supprimes(self):
        qs = CustomUser.objects.filter(
            user_role__isnull=False, is_deleted=True
        ).select_related("user_role__bureau", "user_role__cellule")
        user = self.request.user
        if user.is_superuser:
            return qs
        bureau = get_bureau(user)
        if bureau is None:
            return qs.none()
        return qs.filter(user_role__bureau=bureau)

    @action(detail=False, methods=["get"], url_path="supprimes")
    def supprimes(self, request):
        """Utilisateurs supprimés (soft delete) du bureau."""
        return self._reponse_liste(self._qs_supprimes())

    @action(detail=False, methods=["get"], url_path="user-bureau")
    def user_bureau(self, request):
        """Membres rattachés directement au bureau (hors cellule)."""
        return self._reponse_liste(
            self.get_queryset().filter(user_role__cellule__isnull=True)
        )

    @action(detail=False, methods=["get"], url_path="user-cellule")
    def user_cellule(self, request):
        """Membres rattachés à une cellule."""
        return self._reponse_liste(
            self.get_queryset().filter(user_role__cellule__isnull=False)
        )

    # --- Réinitialisation du mot de passe ---
    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        cible = self._cible(request)  # ← peut_gerer rétabli
        serializer = AdminSetPasswordSerializer(
            data=request.data, context={"cible": cible}
        )
        serializer.is_valid(raise_exception=True)
        cible.set_password(serializer.validated_data["password"])
        cible.save(update_fields=["password"])
        logger.info(
            "RESET_PASSWORD acteur=%s cible=%s", request.user.email, cible.email
        )
        return Response({"detail": "Mot de passe réinitialisé avec succès."})

    # --- Activation / désactivation (idempotentes) ---
    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        cible = self._cible(request)
        cible.is_active = False  # ← is_active, pas is_active
        cible.save(update_fields=["is_active"])
        logger.info("DEACTIVATE acteur=%s cible=%s", request.user.email, cible.email)
        return Response({"detail": "Utilisateur désactivé.", "is_active": False})

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        cible = self._cible(request)
        cible.is_active = True
        cible.save(update_fields=["is_active"])
        logger.info("ACTIVATE acteur=%s cible=%s", request.user.email, cible.email)
        return Response({"detail": "Utilisateur activé.", "is_active": True})
