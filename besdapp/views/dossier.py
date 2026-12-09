from django.db.models import Count, F, Prefetch, Q
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.shortcuts import get_object_or_404
from datetime import date, timedelta
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from besdapp.models import Dossier, EtatAvancement, Roles, CustomUser
from besdapp.models import Bureau
from besdapp.serializer import (
    DossierSerializer,
    EtatAvancementSerializer,
    AffecterSerializer,
    ChangerEtatSerializer,
)
from besdapp import services
from besdapp.services import S
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from besdapp.filters import DossierFilter
from rest_framework.exceptions import PermissionDenied


def _config_periode(periode):
    now = timezone.now()
    if periode == "jour":
        return TruncDay, [(now - timedelta(days=i)).date() for i in range(11, -1, -1)]
    if periode == "semaine":
        out = []
        for i in range(11, -1, -1):
            d = now - timedelta(weeks=i)
            out.append((d - timedelta(days=d.weekday())).date())
        return TruncWeek, out
    if periode == "mois":
        out = []
        for i in range(11, -1, -1):
            y, m = now.year, now.month - i
            while m <= 0:
                m += 12
                y -= 1
            out.append(date(y, m, 1))
        return TruncMonth, out
    if periode == "annee":
        return TruncYear, [date(now.year - i, 1, 1) for i in range(11, -1, -1)]
    return None, None


class DossierViewSet(viewsets.ModelViewSet):
    serializer_class = DossierSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = DossierFilter

    # ---------- Visibilité selon la hiérarchie ----------
    def get_queryset(self):
        user = self.request.user
        if not user or user.is_anonymous:
            return Dossier.objects.none()

        role_obj = getattr(user, "user_role", None)
        if role_obj is None:
            return Dossier.objects.none()
        role = role_obj.nom_role

        # Détenteur actuel = utilisateur de l'état ACTIF
        det = "etats__utilisateur_courant__user_role"
        actif = Q(etats__is_active=True)

        if role == Roles.SECRETAIRE:
            # Secrétaire : seulement le niveau bureaux
            cond = Q(
                **{
                    f"{det}__nom_role__in": [
                        Roles.SECRETAIRE,
                        Roles.CHEF_BUREAU,
                        Roles.CHEF_ADJOINT_BUREAU,
                    ]
                }
            )

        elif role in (Roles.CHEF_BUREAU, Roles.CHEF_ADJOINT_BUREAU):
            bureau = role_obj.role_bureau.bureau
            cond = Q(**{f"{det}__role_bureau__bureau": bureau}) | Q(
                **{f"{det}__role_cellule__cellule__bureau": bureau}
            )

        elif role in (Roles.CHEF_CELLULE, Roles.CHEF_CELLULE_ADJOINT):
            cond = Q(**{f"{det}__role_cellule__cellule": role_obj.role_cellule.cellule})

        elif role == Roles.CONSEILLER:
            cond = Q(etats__utilisateur_courant=user)

        else:
            return Dossier.objects.none()

        # QUI DETIENT ACTUELLEMENT LE DOSSIER (ETAT ACTIF) + périmètre hiérarchie
        dossiers = Dossier.objects.filter(actif & cond).distinct()
        # dossiers = Dossier.objects.filter(
        #     (actif & cond)  # périmètre actuel (hiérarchie)
        #     | Q(etats__auteur=user)  # j'ai fait une action dessus
        #     | Q(etats__utilisateur_courant=user)  # je l'ai déjà détenu
        # ).distinct()

        etat_actif_qs = (
            EtatAvancement.objects.filter(is_active=True)
            .select_related(
                "utilisateur_courant",
                "utilisateur_courant__user_role",
                "utilisateur_courant__user_role__role_bureau__bureau",
                "utilisateur_courant__user_role__role_cellule__cellule__bureau",
            )
            .annotate(
                role=F("utilisateur_courant__user_role__nom_role"),
                bureau_cellule=F(
                    "utilisateur_courant__user_role__role_cellule__cellule__nom_cellule"
                ),
                bureau_name=F(
                    "utilisateur_courant__user_role__role_cellule__cellule__bureau__nom_bureau"
                ),
            )
        )
        return dossiers.prefetch_related(
            Prefetch("etats", queryset=etat_actif_qs, to_attr="etats_actifs")
        ).order_by("-created_at")

    # ---------- Création ----------
    def perform_create(self, serializer):
        try:
            dossier = services.enregistrer_dossier(
                self.request.user, **serializer.validated_data
            )
        except PermissionError as e:
            raise PermissionDenied(str(e))
        serializer.instance = dossier

    # GET /dossiers/cibles/  -> alimente le menu déroulant du front
    @action(detail=False, methods=["get"], url_path="cibles")
    def cibles(self, request):
        user = request.user
        if user.user_role.nom_role == Roles.SECRETAIRE:
            return Response(
                {
                    "type": "bureau",
                    "cibles": [
                        {"id": b.id, "nom": b.nom_bureau} for b in Bureau.objects.all()
                    ],
                }
            )
        return Response(
            {
                "type": "utilisateur",
                "cibles": [
                    {
                        "id": u.id,
                        "nom": u.nom,
                        "prenom": u.prenom,
                        "role": u.user_role.nom_role,
                    }
                    for u in services.cibles_possibles(user)
                ],
            }
        )

    # ---------- Actions existantes corrigées ----------
    @action(detail=True, methods=["post"], url_path="add-document")
    @transaction.atomic
    def add_document(self, request, pk=None):
        dossier = self.get_object()
        etat = EtatAvancement.objects.filter(
            dossier=dossier, utilisateur_courant=request.user, is_active=True
        ).first()
        if not etat:
            return Response({"detail": "Vous ne détenez pas ce dossier."}, status=403)
        # ... reste inchangé

    @action(detail=True, methods=["get"], url_path="activite-recente")
    def activite_recente(self, request, pk=None):
        dossier = self.get_object()
        activites = dossier.etats.select_related(
            "auteur", "utilisateur_courant", "utilisateur_courant__user_role"
        ).order_by("-created_at")
        return Response(DossierActivitySerializer(activites, many=True).data)

    @action(detail=True, methods=["get"])
    def etapes(self, request, pk=None):
        etats = self.get_object().etats.select_related("auteur", "utilisateur_courant")
        return Response(EtatAvancementSerializer(etats, many=True).data)

    @action(detail=False, methods=["get"], url_path="statistiques")
    def statistiques(self, request):
        trunc, periods = _config_periode(request.query_params.get("periode"))
        if not trunc:
            return Response({"error": "Période invalide"}, status=400)

        qs = (
            self.get_queryset()
            .filter(created_at__date__gte=periods[0])
            .order_by()
            .annotate(period=trunc("created_at"))
            .values("period")
            .annotate(count=Count("id", distinct=True))
        )
        data = {i["period"].date(): i["count"] for i in qs}
        return Response([{"period": p, "count": data.get(p, 0)} for p in periods])

    @action(detail=False, methods=["get"], url_path="statistiques_dossier_traite")
    def statistiques_dossier_traite(self, request):
        trunc, periods = _config_periode(request.query_params.get("periode"))
        if not trunc:
            return Response({"error": "Période invalide"}, status=400)

        # PAS is_active=True : un dossier traité passe ensuite en validation/archive,
        # son état TRAITE n'est donc plus actif.
        qs = (
            EtatAvancement.objects.filter(
                status=S.TRAITE,
                created_at__date__gte=periods[0],
                dossier__in=self.get_queryset().values("pk"),
            )
            .annotate(period=trunc("created_at"))
            .values("period")
            .annotate(count=Count("dossier", distinct=True))
        )
        data = {i["period"].date(): i["count"] for i in qs}
        return Response([{"period": p, "count": data.get(p, 0)} for p in periods])

    @action(detail=False, methods=["get"], url_path="total-count")
    def total_dossiers(self, request):
        ids = self.get_queryset().values("pk")
        par_statut = dict(
            EtatAvancement.objects.filter(is_active=True, dossier__in=ids)
            .values_list("status")
            .annotate(n=Count("dossier", distinct=True))
        )
        return Response(
            {
                "total_dossiers": self.get_queryset().count(),
                "total_par_etat": {
                    s: par_statut.get(s, 0) for s in EtatAvancement.Status.values
                },
            }
        )

    @action(detail=False, methods=["get"], url_path="count_dossiers")
    def count_dossiers(self, request):
        qs = self.filter_queryset(self.get_queryset())
        etats = EtatAvancement.objects.filter(
            is_active=True, dossier__in=qs.values("pk")
        )
        return Response(
            {
                "total_dossiers": qs.count(),
                "dossiers_assignes": etats.exclude(status=S.CREE).count(),
                "dossiers_non_assignes": etats.filter(status=S.CREE).count(),
                # affectés à moi, pas encore reçus
                "dossiers_nouveaux": etats.filter(
                    status=S.AFFECTE, utilisateur_courant=request.user
                ).count(),
            }
        )

    @action(detail=False, methods=["get"])
    def classification_niveau_priorite(self, request):
        qs = self.get_queryset()
        data = dict(
            qs.order_by()
            .values_list("niveau_priorite")
            .annotate(n=Count("id", distinct=True))
        )
        return Response(
            {
                "total_dossiers": qs.count(),
                "resultats": [
                    {"niveau_priorite": n, "total": data.get(n, 0)}
                    for n in Dossier.NiveauPriorite.values
                ],  # 0 si aucun
            }
        )

    def _appliquer(self, request, dossier, statut, destinataire=None, bureau=None):
        try:
            etat = services.changer_etat(
                dossier=dossier,
                auteur=request.user,
                nouveau_statut=statut,
                destinataire=destinataire,
                bureau=bureau,
            )
        except PermissionError as e:
            return Response({"detail": str(e)}, status=status.HTTP_403_FORBIDDEN)
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            EtatAvancementSerializer(etat).data, status=status.HTTP_201_CREATED
        )

    # POST /dossiers/{id}/affecter/   {"destinataire": 5}  ou  {"bureau": 2}
    @action(detail=True, methods=["post"], url_path="affecter")
    def affecter(self, request, pk=None):
        dossier = self.get_object()
        s = AffecterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return self._appliquer(
            request,
            dossier,
            S.AFFECTE,
            s.validated_data.get("destinataire"),
            s.validated_data.get("bureau"),
        )

    @action(detail=False, methods=["get"])
    def recent_dossiers(self, request):
        # get_queryset respecte déjà la visibilité et le soft delete (à vérifier dans SoftDeleteModel)
        return Response(self.get_serializer(self.get_queryset()[:5], many=True).data)

    # POST /dossiers/{id}/changer-etat/   {"status": "RECU"}
    @action(detail=True, methods=["post"], url_path="changer-etat")
    def changer_etat(self, request, pk=None):
        dossier = self.get_object()
        s = ChangerEtatSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        return self._appliquer(
            request, dossier, d["status"], d.get("destinataire"), d.get("bureau")
        )

    # GET /dossiers/{id}/etats/
    @action(detail=True, methods=["get"], url_path="etats")
    def etats(self, request, pk=None):
        dossier = self.get_object()
        qs = dossier.etats.select_related(
            "auteur", "utilisateur_courant", "etats_precedents"
        ).order_by("created_at")
        return Response(EtatAvancementSerializer(qs, many=True).data)
