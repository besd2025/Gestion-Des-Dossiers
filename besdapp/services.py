from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from besdapp.models import Dossier, EtatAvancement, Roles
from besdapp.models.authentification import CustomUser

S = EtatAvancement.Status
ROLES_BUREAU = (Roles.CHEF_BUREAU, Roles.CHEF_ADJOINT_BUREAU)

# (SECRETAIRE : affecter uniquement)
STATUTS_PAR_ROLE = {Roles.SECRETAIRE: {S.AFFECTE}}


# ---------- HIERARCHIE ----------
def _bureau_de(user):
    role = getattr(user, "user_role", None)
    rb = getattr(role, "role_bureau", None)
    return rb.bureau if rb else None


# ---------- LES CHEFS DE BUREAU ----------
def _chefs_bureau(bureau):
    return CustomUser.objects.filter(
        is_active=True,
        user_role__nom_role__in=ROLES_BUREAU,
        user_role__role_bureau__bureau=bureau,
    )


# ---------- LES DROITS POUR CHEF BUREAU ET SON ADJOINT DU MEME BUREAU ----------
def _meme_niveau_bureau(a, b):
    """Chef et adjoint du même bureau ont les mêmes droits."""
    if (
        a.user_role.nom_role not in ROLES_BUREAU
        or b.user_role.nom_role not in ROLES_BUREAU
    ):
        return False
    bureau = _bureau_de(a)
    return bureau is not None and bureau == _bureau_de(b)


# ---------- ACTIONS A FAIRE SELON LE RÔLE ----------
def peut_agir_sur(etat, user):
    detenteur = etat.utilisateur_courant
    return detenteur is not None and (
        detenteur.pk == user.pk or _meme_niveau_bureau(detenteur, user)
    )


# ---------- CIBLES POSSIBLES D'AFFECTATION ----------
def cibles_possibles(user):
    role_obj = user.user_role
    role = role_obj.nom_role
    users = CustomUser.objects.filter(is_active=True)

    if role == Roles.SECRETAIRE:
        return users.filter(user_role__nom_role__in=ROLES_BUREAU)

    if role in ROLES_BUREAU:
        bureau = role_obj.role_bureau.bureau
        return users.filter(
            Q(
                user_role__nom_role=Roles.CONSEILLER,
                user_role__role_bureau__bureau=bureau,
            )
            | Q(
                user_role__nom_role=Roles.CHEF_CELLULE,
                user_role__role_cellule__cellule__bureau=bureau,
            )
        ).distinct()

    if role == Roles.CHEF_CELLULE:
        cellule = role_obj.role_cellule.cellule
        return users.filter(
            user_role__role_cellule__cellule=cellule,
            user_role__nom_role__in=[Roles.CHEF_CELLULE_ADJOINT, Roles.CONSEILLER],
        ).exclude(pk=user.pk)

    return users.none()


# ---------- ACTIONS D'AFFECTATION ----------
def _resoudre_destinataire(auteur, destinataire, bureau):
    if bureau is not None:
        if auteur.user_role.nom_role != Roles.SECRETAIRE:
            raise PermissionError("Seul le secrétaire affecte à un bureau.")
        chefs = _chefs_bureau(bureau)
        destinataire = (
            chefs.filter(user_role__nom_role=Roles.CHEF_BUREAU).first() or chefs.first()
        )
        if not destinataire:
            raise ValueError("Ce bureau n'a ni chef ni adjoint actif.")

    if (
        not destinataire
        or not cibles_possibles(auteur).filter(pk=destinataire.pk).exists()
    ):
        raise PermissionError("Affectation non autorisée pour votre rôle.")
    return destinataire


# ---------- CREATION DU DOSSIER ----------
@transaction.atomic
def enregistrer_dossier(auteur, **data):
    if auteur.user_role.nom_role not in (Roles.SECRETAIRE, *ROLES_BUREAU):
        raise PermissionError("Vous ne pouvez pas enregistrer de dossier.")
    dossier = Dossier.objects.create(enregistre_par=auteur, **data)
    EtatAvancement.objects.create(
        dossier=dossier, auteur=auteur, utilisateur_courant=auteur, status=S.CREE
    )
    return dossier


# ---------- CHANGEMENT D'ÉTAT ----------
@transaction.atomic
def changer_etat(dossier, auteur, nouveau_statut, destinataire=None, bureau=None):
    actuel = (
        EtatAvancement.objects.select_for_update()
        .filter(dossier=dossier, is_active=True)
        .first()
    )
    if not actuel:
        raise ValueError("Ce dossier n'a pas d'état actif.")

    permis = STATUTS_PAR_ROLE.get(auteur.user_role.nom_role)
    if permis is not None and nouveau_statut not in permis:
        raise PermissionError("Votre rôle ne permet pas cette action.")

    if not peut_agir_sur(actuel, auteur):
        raise PermissionError("Ce dossier ne vous est pas affecté.")

    if not actuel.peut_passer_a(nouveau_statut):
        raise ValueError(f"Transition interdite : {actuel.status} → {nouveau_statut}")

    detenteur = auteur
    seen_at = None

    if nouveau_statut == S.AFFECTE:
        detenteur = _resoudre_destinataire(auteur, destinataire, bureau)

    elif nouveau_statut == S.RETOURNE:
        affectation = None
        for e in (
            EtatAvancement.objects.filter(dossier=dossier, status=S.AFFECTE)
            .exclude(auteur=auteur)
            .select_related("auteur", "utilisateur_courant")
            .order_by("-created_at")
        ):
            if e.utilisateur_courant and (
                e.utilisateur_courant.pk == auteur.pk
                or _meme_niveau_bureau(e.utilisateur_courant, auteur)
            ):
                affectation = e
                break
        if not affectation or not affectation.auteur:
            raise ValueError("Aucun expéditeur à qui retourner le dossier.")
        detenteur = affectation.auteur

    elif nouveau_statut == S.RECU:
        seen_at = timezone.now()

    actuel.is_active = False
    actuel.save(update_fields=["is_active"])

    return EtatAvancement.objects.create(
        dossier=dossier,
        etats_precedents=actuel,
        auteur=auteur,
        utilisateur_courant=detenteur,
        status=nouveau_statut,
        is_seen_at=seen_at,
        is_active=True,
    )
