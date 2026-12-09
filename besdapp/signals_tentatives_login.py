from django.dispatch import receiver
from axes.signals import user_locked_out
from rest_framework.exceptions import APIException


class AccountLockedException(APIException):
    status_code = 429
    default_detail = (
        "Trop de tentatives de connexion. " "Veuillez réessayer dans une minute."
    )
    default_code = "account_locked"


@receiver(user_locked_out)
def raise_account_locked(*args, **kwargs):
    raise AccountLockedException()
