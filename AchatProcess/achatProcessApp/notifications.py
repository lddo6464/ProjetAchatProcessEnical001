import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.utils.html import escape

from .models import Historique, User


logger = logging.getLogger(__name__)


BULK_ACTIONS = {
    "VALIDATION_DO",
    "REFUS_DO",
    "VALIDATION_DFCG",
    "REFUS_DFCG",
    "VALIDATION_DFG",
    "REFUS_DFG",
    "VALIDATION_PRESIDENT",
    "REFUS_PRESIDENT",
    "REPRISE",
    "MODIFICATIONS_PRIX_DO",
    "FICHIERS_JOINTS_DO",
}


def _emails(qs):
    return set(
        qs.exclude(Q(email__isnull=True) | Q(email=""))
        .values_list("email", flat=True)
    )


def _dg_filiale(filiale):
    return User.objects.filter(role="DG", filiale=filiale)


def _dos():
    return User.objects.filter(role="DO")


def _dfgs():
    return User.objects.filter(role="DFCG")


def _presidents():
    return User.objects.filter(role="PRESIDENT")


def _drop_actor(recipients, actor):
    if actor and actor.email:
        recipients.discard(actor.email)
    return recipients


def _recipients_for_historique(h):
    demandeur = h.demande.user
    actor = h.user
    action = h.action
    recipients = set()

    # Les validations/refus au niveau article doivent aussi notifier.
    # On ne court-circuite donc plus les historiques lies a un article.

    # SOUMISSION : la demande creee par le DG part au DO.
    if action == "SOUMISSION":
        recipients |= _emails(_dos())
        # On notifie aussi le createur (echo).
        if demandeur.email:
            recipients.add(demandeur.email)
        return _drop_actor(recipients, actor)

    # GENERATION_BC : DO genere le BC -> notifier DG createur + DFCG + President.
    if action == "GENERATION_BC":
        recipients.add(demandeur.email)
        recipients |= _emails(_dfgs())
        recipients |= _emails(_presidents())
        return _drop_actor(recipients, actor)

    # Validations / refus / reprise / commentaire : logique par role.
    if actor.role == "DO":
        # DO valide -> DFCG ; DO refuse -> DG createur seul.
        recipients.add(demandeur.email)
        if action == "VALIDATION_DO":
            recipients |= _emails(_dfgs())
        # MODIFICATIONS_PRIX_DO / FICHIERS_JOINTS_DO : on informe le DG createur.

    elif actor.role == "DFCG":
        # DFCG valide -> selon montant : <=200k = final (DO informe), >200k = President.
        recipients.add(demandeur.email)
        recipients |= _emails(_dos())
        if action in {"VALIDATION_DFCG", "VALIDATION_DFG"}:
            montant = h.demande.montant or 0
            if montant > 200000:
                recipients |= _emails(_presidents())

    elif actor.role == "PRESIDENT":
        recipients.add(demandeur.email)
        recipients |= _emails(_dos())
        recipients |= _emails(_dfgs())

    elif actor.role == "DG":
        # DG ne valide pas mais peut faire une REPRISE / COMMENTAIRE sur sa demande.
        recipients |= _emails(_dos())

    return _drop_actor(recipients, actor)


def _subject(h):
    return f"[ProcessAchat] DA-{h.demande_id} - {h.get_action_display()}"



def _body(h):
    demande = h.demande
    auteur = h.user
    article = h.article

    commentaire = escape(h.commentaire.strip()) if h.commentaire else "-"

    html = f"""
    <p>Bonjour Monsieur/Madame,</p>
    <p>Une action a été effectuée dans <strong>ProcessAchat</strong>.</p>

    <p>
      <strong>Demande</strong> : DA-{h.demande_id}<br> <strong>Action</strong> : {escape(h.get_action_display())}.<br>
      <strong>Date action</strong> : {h.date_action.strftime('%d/%m/%Y %H:%M')} <br> <strong>Demandeur</strong> : {escape(demande.user.prenom)} {escape(demande.user.nom)}.<br>
      <strong>Auteur de l'action</strong> : {escape(auteur.prenom)} {escape(auteur.nom)} ({escape(auteur.role)}).<br>
      <strong>Filiale</strong> : {escape(demande.user.filiale)}
    </p>
    """

    if article:
        html += f"""
        <p>
          <strong>Article</strong> : {escape(article.nom_article)}.<br><strong> Quantité</strong> : {article.quantite}<br> <strong>Prix unitaire</strong> : {article.prix_unitaire} FCFA</p>
        """

    html += f"""
    <p><strong>Commentaire</strong> : {commentaire}</p>
    <p style="color:#666;">Ceci est un message automatique. Merci de ne pas y répondre.</p>
    """
    return html

# def _body(h):
#     demande = h.demande
#     auteur = h.user
#     article = h.article

#     statut_demande = (
#         demande.get_statut_display()
#         if hasattr(demande, "get_statut_display")
#         else demande.statut
#     )

#     lignes = [
#         "Bonjour (Monsieur, Madame),",
#         "",
#         "Une action a été effectuée dans ProcessAchat.",
#         "",
#         f"Demande : DA-{h.demande_id} avec pour", f"Action : {h.get_action_display()} ({h.action})",
       
#         f"Date action       : {h.date_action.strftime('%d/%m/%Y %H:%M')}",
#         "",
       
#         f"Demandeur         : {demande.user.prenom} {demande.user.nom}",
#         f"Auteur action     : {auteur.prenom} {auteur.nom} ({auteur.role})",
#         f"Filiale           : {demande.user.filiale}",
#         f"Statut globale demande    : {statut_demande}",
#     ]

#     if article:
#         statut_article = (
#             article.get_statut_article_display()
#             if hasattr(article, "get_statut_article_display")
#             else article.statut_article
#         )
#         lignes.extend([
#             "",
            
#             f"Nom article       : {article.nom_article}",
#             f"Quantite          : {article.quantite}",
#             f"Prix unitaire     : {article.prix_unitaire} FCFA",
#             f"Statut article    : {statut_article}",
#         ])

#     lignes.extend([
#         "",
#         f"Commentaire       : {h.commentaire.strip() if h.commentaire else '-'}",
#         "",
#         "Ceci est un message automatique. Merci de ne pas y repondre.",
#     ])

#     return "\n".join(lignes)

# def _body(h):
#     scope = "Article" if h.article_id else "Global"
#     return (
#         f"Demande: DA-{h.demande_id}\n"
#         f"Action: {h.get_action_display()} ({h.action})\n"
#         f"Auteur: {h.user.prenom} {h.user.nom} ({h.user.role})\n"
#         f"Filiale: {h.demande.user.filiale}\n"
#         f"Portee: {scope}\n"
#         f"Statut actuel: {h.demande.statut}\n"
#         f"Commentaire: {h.commentaire or '-'}\n"
#     )


def notify_historique(historique_id):
    try:
        h = Historique.objects.select_related(
            "user",
            "demande",
            "demande__user",
            "article",
        ).get(id=historique_id)
    except Historique.DoesNotExist:
        return

    recipients = sorted(_recipients_for_historique(h))
    if not recipients:
        return

    try:
        send_mail(
            
            subject=_subject(h),
            message=f"[ProcessAchat] DA-{h.demande_id} - {h.get_action_display()} effectuée",
            html_message=_body(h),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=False,
            # subject=_subject(h),
            # message=_body(h),
            # from_email=settings.DEFAULT_FROM_EMAIL,
            # recipient_list=recipients,
            # fail_silently=False,
        )
    except Exception as exc:
        # Ne jamais bloquer le flux metier si l'envoi SMTP echoue.
        logger.exception(
            "Email notification failed for historique_id=%s demande_id=%s: %s",
            h.id,
            h.demande_id,
            exc,
        )