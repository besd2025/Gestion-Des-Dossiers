from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ReadOnlyModelViewSet

from besdapp.models import Roles
from besdapp.permissions import get_bureau
from besdapp.serializer import RoleSerializer


class RoleViewSet(ReadOnlyModelViewSet):
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Roles.objects.select_related("user", "bureau", "cellule")
        user = self.request.user
        if user.is_superuser:
            return qs
        bureau = get_bureau(user)
        return qs.filter(bureau=bureau) if bureau else qs.none()
