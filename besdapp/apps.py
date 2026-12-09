from django.apps import AppConfig


class BesdappConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "besdapp"

    def ready(self):
        from . import signals_notifications
        from . import signals_tentatives_login
