from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Historique
from .notifications import notify_historique


@receiver(post_save, sender=Historique)
def historique_created(sender, instance, created, **kwargs):
    if not created:
        return
    transaction.on_commit(lambda: notify_historique(instance.id))