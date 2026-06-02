from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('achatProcessApp', '0006_demandearticle_description'),
    ]

    operations = [
        migrations.AlterField(
            model_name='boncommande',
            name='demande',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='bons_commandes', to='achatProcessApp.demandeachat'),
        ),
        migrations.AddField(
            model_name='boncommande',
            name='articles',
            field=models.ManyToManyField(blank=True, related_name='bons_commandes', to='achatProcessApp.demandearticle'),
        ),
    ]
