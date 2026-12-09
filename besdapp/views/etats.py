from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from besdapp.models.etats import EtatAvancement
from besdapp.serializer import EtatAvancementSerializer


class EtatViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EtatAvancementSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = EtatAvancement.objects.select_related(
            "dossier", "auteur", "utilisateur_courant", "etats_precedents"
        ).order_by("dossier", "created_at")
        dossier_id = self.request.query_params.get("dossier")
        return qs.filter(dossier_id=dossier_id) if dossier_id else qs

    @action(detail=False, methods=["get"], url_path="actifs")
    def actifs(self, request):
        """États actifs (un par dossier). Ancien 'ListEtatavancement'."""
        qs = self.get_queryset().filter(is_active=True)
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=["get"], url_path="mes-dossiers")
    def mes_dossiers(self, request):
        qs = self.get_queryset().filter(
            is_active=True, utilisateur_courant=request.user
        )
        return Response(self.get_serializer(qs, many=True).data)
