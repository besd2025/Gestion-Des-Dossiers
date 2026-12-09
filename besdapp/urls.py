from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views.authentification import CustomUserViewSet
from .views.bureau import BureauViewSet
from .views.cellule import CelluleViewSet
from .views.document import DocumentViewSet
from .views.dossier import DossierViewSet
from .views.etats import EtatViewSet
from .views.notification import MessageViewSet, NotificationViewSet
from .views.roles import RoleViewSet

router = DefaultRouter()
router.register(r"utilisateurs", CustomUserViewSet, basename="utilisateur")
router.register(r"roles", RoleViewSet, basename="role")
router.register(r"bureaux", BureauViewSet, basename="bureau")
router.register(r"cellules", CelluleViewSet, basename="cellule")
router.register(r"dossiers", DossierViewSet, basename="dossier")
router.register(r"etatavancement", EtatViewSet, basename="etat_avancement")
router.register(r"documents", DocumentViewSet, basename="document")
router.register(r"notifications", NotificationViewSet, basename="notification")
router.register(r"message", MessageViewSet, basename="msg")

urlpatterns = [
    path("", include(router.urls)),
]
