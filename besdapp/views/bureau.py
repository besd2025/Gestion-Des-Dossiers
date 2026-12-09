from django.db.models import Count
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from besdapp.models import Bureau, EtatAvancement
from besdapp.models.roles import Roles
from besdapp.permissions import (
    EstSuperUser,
    PeutConsulterCellulesBureau,
    get_bureaux_visibles,
)
from besdapp.serializer import BureauSerializer, CelluleSerializer, RoleSerializer


class BureauViewSet(viewsets.ModelViewSet):
    serializer_class = BureauSerializer

    def get_permissions(self):
        if self.action in (
            "create",
            "update",
            "partial_update",
            "destroy",
        ):
            return [EstSuperUser()]

        if self.action in (
            "cellules",
            "compter_cellules",
            "All_User_BurRole",
            "statistiques_dossiers",
        ):
            return [IsAuthenticated(), PeutConsulterCellulesBureau()]

        return [IsAuthenticated()]

    def get_queryset(self):
        return get_bureaux_visibles(self.request.user).order_by("id")

    @action(detail=True, methods=["get"])
    def cellules(self, request, pk=None):
        bureau = self.get_object()
        cellules = bureau.cellules.select_related("bureau").order_by("id")
        return Response(CelluleSerializer(cellules, many=True).data)

    @action(detail=True, methods=["get"])
    def compter_cellules(self, request, pk=None):
        bureau = self.get_object()
        return Response(
            {"bureau": bureau.nom_bureau, "total_cellules": bureau.cellules.count()}
        )

    @action(detail=True, methods=["get"])
    def All_User_BurRole(self, request, pk=None):
        bureau = self.get_object()
        roles = (
            Roles.objects.filter(bureau=bureau)
            .select_related("user", "bureau", "cellule")
            .order_by("id")
        )
        return Response(RoleSerializer(roles, many=True).data)

    @action(detail=True, methods=["get"])
    def statistiques_dossiers(self, request, pk=None):
        bureau = self.get_object()
        prefix = "user_actual__user_role__cellule"

        stats_queryset = (
            EtatAvancement.objects.filter(
                is_active=True,
                status__in=[
                    EtatAvancement.Status.in_processing,
                    EtatAvancement.Status.processed,
                ],
                user_actual__isnull=False,
                **{f"{prefix}__bureau_id": bureau.id},
            )
            .values(f"{prefix}__id", f"{prefix}__nom_cellule", "status")
            .annotate(total=Count("dossier", distinct=True))
        )

        statistiques = {}
        for item in stats_queryset:
            cid = item[f"{prefix}__id"]
            stat = statistiques.setdefault(
                cid,
                {
                    "cellule_id": cid,
                    "nom_cellule": item[f"{prefix}__nom_cellule"],
                    "total_dossiers": 0,
                    "par_status": {"IN_PROCESSING": 0, "PROCESSED": 0},
                },
            )
            stat["par_status"][item["status"]] = item["total"]
            stat["total_dossiers"] += item["total"]

        return Response(
            {
                "bureau_id": bureau.id,
                "nom_bureau": bureau.nom_bureau,
                "statistiques": list(statistiques.values()),
            }
        )
