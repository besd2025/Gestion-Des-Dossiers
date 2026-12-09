from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from besdapp.models import Cellule, CustomUser, Dossier
from besdapp.permissions import (
    EstSuperUser,
    get_cellules_visibles,
)

from besdapp.serializer import (
    CelluleSerializer,
    CustomUserSerializer,
    DossierSerializer,
)

STATUTS = {
    "tot_return": "RETURN",
    "tot_assign": "ASSIGN",
    "tot_send": "SEND",
    "tot_recu": "RECU",
    "tot_en_cours": "IN PROCESSING",
    "tot_valide": "VALIDATED",
    "tot_rejete": "REJECT",
    "tot_en_validation": "IN_VALIDATION",
    "tot_archive": "ARCHIVED",
}
DOSSIERS = "roles__user__dossiers_assignes"


class CelluleViewSet(viewsets.ModelViewSet):
    serializer_class = CelluleSerializer

    def get_permissions(self):
        if self.action in (
            "create",
            "update",
            "partial_update",
            "destroy",
        ):
            return [EstSuperUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        return (
            get_cellules_visibles(self.request.user)
            .select_related("bureau")
            .order_by("id")
        )

    @action(detail=True, methods=["get"])
    def user_cellul_role(self, request, pk=None):
        cellule = self.get_object()
        users = (
            CustomUser.objects.filter(user_role__cellule=cellule)
            .select_related("user_role__bureau", "user_role__cellule")
            .order_by("id")
        )
        return Response(CustomUserSerializer(users, many=True).data)

    @action(detail=True, methods=["get"])
    def All_doss_cellule(self, request, pk=None):
        cellule = self.get_object()
        dossiers = Dossier.objects.filter(
            dossier__user_actual__user_role__cellule=cellule
        ).distinct()
        return Response(DossierSerializer(dossiers, many=True).data)

    @action(detail=False, methods=["get"])
    def stat_cel(self, request):
        annotations = {
            champ: Count(
                f"{DOSSIERS}__dossier",
                filter=Q(**{f"{DOSSIERS}__status": statut}),
                distinct=True,
            )
            for champ, statut in STATUTS.items()
        }
        qs = (
            self.get_queryset()
            .annotate(
                tot_doss_cel=Count(f"{DOSSIERS}__dossier", distinct=True),
                **annotations,
            )
            .values(
                "id", "nom_cellule", "code_cellule", "tot_doss_cel", *STATUTS.keys()
            )
        )
        return Response(list(qs))
