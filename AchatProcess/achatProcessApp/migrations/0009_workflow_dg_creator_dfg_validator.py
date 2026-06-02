# Migration : nouveau workflow
# DG = createur (n'est plus validateur).
# DFG ajoute comme validateur entre DO et PRESIDENT.
# - Met a jour les choices STATUT pour DemandeAchat et DemandeArticle.
# - Convertit les anciens statuts EN_ATTENTE_DG / REFUSEE_DG en EN_ATTENTE_DO / REFUSEE_DO.

from django.db import migrations, models


def migrer_anciens_statuts(apps, schema_editor):
    DemandeAchat = apps.get_model('achatProcessApp', 'DemandeAchat')
    DemandeArticle = apps.get_model('achatProcessApp', 'DemandeArticle')

    # Demandes : EN_ATTENTE_DG -> EN_ATTENTE_DO, REFUSEE_DG -> REFUSEE_DO
    DemandeAchat.objects.filter(statut='EN_ATTENTE_DG').update(statut='EN_ATTENTE_DO')
    DemandeAchat.objects.filter(statut='REFUSEE_DG').update(statut='REFUSEE_DO')

    # Articles : EN_ATTENTE_DG -> EN_ATTENTE_DO, REFUSEE_DG -> REFUSEE_DO
    DemandeArticle.objects.filter(statut_article='EN_ATTENTE_DG').update(statut_article='EN_ATTENTE_DO')
    DemandeArticle.objects.filter(statut_article='REFUSEE_DG').update(statut_article='REFUSEE_DO')


def revert_statuts(apps, schema_editor):
    # Reversal best-effort : on remet les anciens labels DG.
    DemandeAchat = apps.get_model('achatProcessApp', 'DemandeAchat')
    DemandeArticle = apps.get_model('achatProcessApp', 'DemandeArticle')
    DemandeAchat.objects.filter(statut='EN_ATTENTE_DO').update(statut='EN_ATTENTE_DG')
    DemandeAchat.objects.filter(statut='REFUSEE_DO').update(statut='REFUSEE_DG')
    DemandeArticle.objects.filter(statut_article='EN_ATTENTE_DO').update(statut_article='EN_ATTENTE_DG')
    DemandeArticle.objects.filter(statut_article='REFUSEE_DO').update(statut_article='REFUSEE_DG')


class Migration(migrations.Migration):

    dependencies = [
        ('achatProcessApp', '0008_alter_demandeachat_statut'),
    ]

    operations = [
        # 1) Met a jour les choices DemandeAchat.statut (ajout DFG, retrait DG).
        migrations.AlterField(
            model_name='demandeachat',
            name='statut',
            field=models.CharField(
                choices=[
                    ('EN_ATTENTE_DO', 'En attente validation DO'),
                    ('REFUSEE_DO', 'Refusee par DO'),
                    ('EN_ATTENTE_DFG', 'En attente validation DFG'),
                    ('REFUSEE_DFG', 'Refusee par DFG'),
                    ('EN_ATTENTE_PRESIDENT', 'En attente validation President'),
                    ('REFUSEE_PRESIDENT', 'Refusee par President'),
                    ('VALIDEE_DFG', 'Validee par DFG'),
                    ('VALIDEE_PRESIDENT', 'Validee par President'),
                    ('BON_COMMANDE_GENERE', 'Bon de Commande genere'),
                    ('COMPLETEE', 'Completee'),
                    ('PARTIELLE', 'Partielle'),
                    ('A_REPRENDRE', 'A reprendre'),
                ],
                default='EN_ATTENTE_DO',
                max_length=35,
            ),
        ),
        # 2) Met a jour les choices DemandeArticle.statut_article (ajout DFG, retrait DG).
        migrations.AlterField(
            model_name='demandearticle',
            name='statut_article',
            field=models.CharField(
                choices=[
                    ('EN_ATTENTE_DO', 'En attente DO'),
                    ('REFUSEE_DO', 'Refusee par DO'),
                    ('EN_ATTENTE_DFG', 'En attente DFG'),
                    ('REFUSEE_DFG', 'Refusee par DFG'),
                    ('VALIDEE_DFG', 'Validee DFG'),
                    ('EN_ATTENTE_PRESIDENT', 'En attente President'),
                    ('REFUSEE_PRESIDENT', 'Refusee par President'),
                    ('VALIDEE_PRESIDENT', 'Validee President'),
                    ('A_REPRENDRE', 'A reprendre'),
                ],
                default='EN_ATTENTE_DO',
                max_length=25,
            ),
        ),
        # 3) Met a jour les choices Historique.action (ajout DFG, prix DO, fichiers DO).
        migrations.AlterField(
            model_name='historique',
            name='action',
            field=models.CharField(
                choices=[
                    ('SOUMISSION', 'Soumission'),
                    ('VALIDATION_DO', 'Validation DO'),
                    ('REFUS_DO', 'Refus DO'),
                    ('MODIFICATIONS_PRIX_DO', 'Modifications prix DO'),
                    ('FICHIERS_JOINTS_DO', 'Fichiers joints DO'),
                    ('VALIDATION_DFG', 'Validation DFG'),
                    ('REFUS_DFG', 'Refus DFG'),
                    ('VALIDATION_PRESIDENT', 'Validation President'),
                    ('REFUS_PRESIDENT', 'Refus President'),
                    ('GENERATION_BC', 'Generation Bon de Commande'),
                    ('COMMENTAIRE', 'Commentaire'),
                    ('REPRISE', 'Reprise'),
                ],
                max_length=25,
            ),
        ),
        # 4) Conversion des donnees existantes.
        migrations.RunPython(migrer_anciens_statuts, revert_statuts),
    ]
