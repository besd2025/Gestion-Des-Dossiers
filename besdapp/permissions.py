from django.core.exceptions import ObjectDoesNotExist
from rest_framework.permissions import BasePermission
from besdapp.models.roles import Roles
from besdapp.models.bureau import Bureau
from besdapp.models.cellule import Cellule

GESTIONNAIRES = {Roles.CHEF_BUREAU, Roles.CHEF_ADJOINT_BUREAU}

CREATION_RULES = {
    Roles.CHEF_BUREAU: {
        Roles.CHEF_ADJOINT_BUREAU,
        Roles.CHEF_CELLULE,
        Roles.CHEF_CELLULE_ADJOINT,
        Roles.CONSEILLER,
    },
    Roles.CHEF_ADJOINT_BUREAU: {
        Roles.CHEF_CELLULE,
        Roles.CHEF_CELLULE_ADJOINT,
        Roles.CONSEILLER,
    },
}


def get_role(user):
    try:
        return user.user_role
    except ObjectDoesNotExist:
        return None


def get_bureau(user):
    role = get_role(user)
    return role.bureau if role else None


class EstGestionnaire(BasePermission):
    """Superuser, chef de bureau ou adjoint."""

    def has_permission(self, request, view):
        u = request.user
        if not u or not u.is_authenticated:
            return False
        if u.is_superuser:
            return True
        role = get_role(u)
        return bool(role and role.nom_role in GESTIONNAIRES)


class EstSuperUser(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_superuser)


def peut_gerer(acteur, cible):
    """vérifie si l'acteur peut gérer le compte cible."""
    if acteur.pk == cible.pk:
        return False
    if acteur.is_superuser:
        return True
    r_acteur, r_cible = get_role(acteur), get_role(cible)
    if not r_acteur or not r_cible:
        return False
    # Vérifier les rôles autorisés.
    roles_autorises = CREATION_RULES.get(r_acteur.nom_role, set())
    if r_cible.nom_role not in roles_autorises:
        return False
    # Vérifier que les deux utilisateurs appartiennent au même bureau.
    if not r_acteur.bureau_id:
        return False

    if r_acteur.bureau_id != r_cible.bureau_id:
        return False

    return True


def get_bureaux_visibles(user):
    if not user.is_authenticated:
        return Bureau.objects.none()

    if user.is_superuser:
        return Bureau.objects.all()

    role = get_role(user)

    if not role:
        return Bureau.objects.none()

    # Le secrétaire voit tous les bureaux.
    if role.nom_role == Roles.SECRETAIRE:
        return Bureau.objects.all()

    # Chef et adjoint voient uniquement leur bureau.
    if role.nom_role in GESTIONNAIRES:
        return Bureau.objects.filter(id=role.bureau_id)

    return Bureau.objects.none()


def get_cellules_visibles(user):
    if not user.is_authenticated:
        return Cellule.objects.none()

    if user.is_superuser:
        return Cellule.objects.all()

    role = get_role(user)

    if not role:
        return Cellule.objects.none()

    # Le secrétaire ne voit aucune cellule.
    if role.nom_role == Roles.SECRETAIRE:
        return Cellule.objects.none()

    # Chef et adjoint de bureau voient toutes les cellules de leur bureau.
    if role.nom_role in GESTIONNAIRES:
        return Cellule.objects.filter(bureau_id=role.bureau_id)

    # Conseillers attache a la cellule voie sa propre cellule.
    if role.nom_role in {
        Roles.CHEF_CELLULE,
        Roles.CHEF_CELLULE_ADJOINT,
        Roles.CONSEILLER,
    }:
        if role.cellule_id:
            return Cellule.objects.filter(id=role.cellule_id)

    return Cellule.objects.none()


# Chef et son adjoint de bureau peuvent consulter les cellules de leur bureau, mais pas le secrétaire ni les conseillers hors cellules.
class PeutConsulterCellulesBureau(BasePermission):

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.is_superuser:
            return True

        role = get_role(user)

        return bool(role and role.nom_role in GESTIONNAIRES)
