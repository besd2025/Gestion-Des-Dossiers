from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView
from besdapp.views.authentification import LogoutView

from besdapp.views.authentification import CustomUserViewSet, LoginView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/login/", LoginView.as_view(), name="login"),
    path(
        "api/v1/register/",
        CustomUserViewSet.as_view({"post": "create"}),
        name="register",
    ),
    path("api/v1/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/v1/logout/", LogoutView.as_view(), name="logout"),
    path("api/v1/", include("besdapp.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
