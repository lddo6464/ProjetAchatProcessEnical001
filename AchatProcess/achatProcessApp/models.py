from django.db import models
from django.utils import timezone
from django.core.validators import FileExtensionValidator
from django.db.models import F, Sum,  DecimalField, ExpressionWrapper
# Md User
class User(models.Model):
    
    ROLES_CHOICES = [
        ('DG', 'Directeur Général'),
        ('DO', 'Directeur des Opérations'),
        ('DFCG', 'Directeur Financier de Control et Gestion'),
        ('PRESIDENT', 'Président'),
    ]
    
    FILIALES_CHOICES = [
        ('GROUP-LD-HOLDINGS','GroupLDHoldings'),
        ('ENICAL', 'Enical'),
        ('NEXTSKILLS', 'NextSkills'),
        ('TELIGENX', 'Teligenx'),
        ('FAGARAPARTNERS', 'FagaraPartners'),
        ('PRESTIGIM', 'Prestigim'),
        ('SINIPROPERTY', 'Siniproperty'),
    ]
    
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    email = models.EmailField(max_length=191, unique=True)
    mot_de_passe = models.CharField(max_length=100)
    role = models.CharField(max_length=20, choices=ROLES_CHOICES)
    filiale = models.CharField(max_length=20, choices=FILIALES_CHOICES)
    date_creation = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.prenom} {self.nom} - {self.role} - {self.filiale}"


# Md DemandeAchat   
class DemandeAchat(models.Model):
    
    URGENCE_CHOICES = [
        ('URGENT', 'Urgent'),
        ('TRES_URGENT', 'Très Urgent'),
        ('NORMAL', 'Normal'),
    ]
    
    TYPE_DEPENSE_CHOICES= [
        ('FONCTIONNEMENT', 'Fonctionnement'),
        ('INVESTISSEMENT', 'Investissement'),
       # ('AUTRES', 'Autres'),
    ]
    ORIGINE_CHOICES=[
        ('LOCAL', 'Local'),
        ('INTERNATIONAL', 'International'),
    ]
    
    STATUT_CHOICES = [
        ('EN_ATTENTE_DO', 'En attente validation DO'),
        ('REFUSEE_DO', 'Refusée par DO'),
        ('EN_ATTENTE_DFCG', 'En attente validation DFCG'),
        ('REFUSEE_DFCG', 'Refusée par DFCG'),
        ('EN_ATTENTE_PRESIDENT', 'En attente validation Président'),
        ('REFUSEE_PRESIDENT', 'Refusée par Président'),
        ('VALIDEE_DFCG', 'Validée par DFCG'),
        ('VALIDEE_PRESIDENT', 'Validée par Président'),
        ('BON_COMMANDE_GENERE', 'Bon de Commande généré'),
        ('COMPLETEE', 'Complétée'),
        ('PARTIELLE', 'Partielle'),
        ('A_REPRENDRE', 'À reprendre'),
    ]
    
    TYPE_ACHAT_CHOICES = [
        ('FOURNITURES', 'Fournitures'),
        ('MATERIEL', 'Matériel'),
        #('AUTRES', 'Autres'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='demandes_soumises')
    type_achat = models.CharField(max_length=20, choices=TYPE_ACHAT_CHOICES)
    montant = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    urgence = models.CharField(max_length=20, choices=URGENCE_CHOICES, default='-')
    description = models.TextField()
    date_soumission = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=35, choices=STATUT_CHOICES, default='EN_ATTENTE_DO')
    designation = models.CharField(max_length=100, blank= True, null= True )
    quantite= models.PositiveIntegerField(blank= True, null= True)
    origine_achat = models.CharField(max_length=20, choices=ORIGINE_CHOICES,default='LOCAL', blank= True, null= True)
    type_depense = models.CharField(max_length=20, choices=TYPE_DEPENSE_CHOICES,default='FONCTIONNEMENT', blank= True, null= True)
    prix_unitaire= models.DecimalField(max_digits=15, decimal_places=2, blank= True, null= True)
    date_besoin = models.DateField(blank= True, null= True)
    devis= models.FileField(upload_to='devis/', validators=[FileExtensionValidator(allowed_extensions=['pdf', 'jpg', 'jpeg', 'png'])], blank=True, null=True)
    prix_total_original_dg = models.DecimalField(max_digits=15, decimal_places=2, default=0, help_text="Montant total soumis par DG")
    prix_total_do = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True, help_text="Montant total après modifications DO")
    
    offre_1 = models.FileField(
        upload_to='offres/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx', 'doc', 'xlsx', 'xls', 'jpg', 'jpeg', 'png'])],
        null=True, blank=True,
        help_text="Première offre/devis (requis si montant >= 10M)"
    )
    offre_2 = models.FileField(
        upload_to='offres/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx', 'doc', 'xlsx', 'xls', 'jpg', 'jpeg', 'png'])],
        null=True, blank=True,
        help_text="Deuxième offre/devis (requis si montant >= 10M)"
    )
    offre_3 = models.FileField(
        upload_to='offres/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx', 'doc', 'xlsx', 'xls', 'jpg', 'jpeg', 'png'])],
        null=True, blank=True,
        help_text="Troisième offre/devis (requis si montant >= 10M)"
    )
    fiche_notation = models.FileField(
        upload_to='notation/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx', 'doc', 'xlsx', 'xls', 'jpg', 'jpeg', 'png'])],
        null=True, blank=True,
        help_text="Fiche de notation fournisseurs (requis si montant >= 10M)"
    )
    closes_fournisseurs = models.FileField(
        upload_to='closes/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx', 'doc', 'xlsx', 'xls', 'jpg', 'jpeg', 'png'])],
        null=True, blank=True,
        help_text="Closes fournisseurs (requis si montant >= 10M)"
    )
    
    facture = models.FileField(
        upload_to='factures/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'jpg', 'jpeg', 'png'])],
        null=True, blank=True,
        help_text="Facture jointe par DO"
    )
    
 
    validee_par_do = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, 
        related_name='validations_do'
    )
    date_validation_do = models.DateTimeField(blank=True, null=True)
    commentaire_do = models.TextField(blank=True, null=True)
    
    validee_par_dfcg = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, 
        related_name='validations_dfcg'
    )
    date_validation_dfcg = models.DateTimeField(blank=True, null=True)
    commentaire_dfcg = models.TextField(blank=True, null=True)
    
    validee_par_president = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, 
        related_name='validations_president'
    )
    date_validation_president = models.DateTimeField(blank=True, null=True)
    commentaire_president = models.TextField(blank=True, null=True)
    date_rejet= models.DateTimeField(blank=True, null=True)
    
    def total_demande(self):
        
        if self.articles.exists():
            from django.db.models.functions import Coalesce
            prix_effectif = Coalesce(F('prix_do_actuel'), F('prix_unitaire'))
            expr = ExpressionWrapper(
                F('quantite') * prix_effectif,
                output_field=DecimalField(max_digits=15, decimal_places=2)
            )
            return self.articles.aggregate(total=Sum(expr))['total'] or 0
        if self.quantite and self.prix_unitaire:
            return self.quantite * self.prix_unitaire
        return 0
    
    def sync_statut_depuis_articles(self):
        qs = self.articles.all()
        if not qs.exists():
            return

        statuts = list(qs.values_list('statut_article', flat=True))

        if all(s == 'REFUSEE_PRESIDENT' for s in statuts):
            self.statut = 'REFUSEE_PRESIDENT'
        elif all(s == 'REFUSEE_DFCG' for s in statuts):
            self.statut = 'REFUSEE_DFCG'
        elif all(s == 'REFUSEE_DO' for s in statuts):
            self.statut = 'REFUSEE_DO'
        elif all(s == 'A_REPRENDRE' for s in statuts):
            self.statut = 'A_REPRENDRE'
        elif any(s in ['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT', 'A_REPRENDRE'] for s in statuts):
            self.statut = 'PARTIELLE'
        elif all(s == 'VALIDEE_PRESIDENT' for s in statuts):
            self.statut = 'VALIDEE_PRESIDENT'
        elif all(s == 'VALIDEE_DFCG' for s in statuts):
            self.statut = 'VALIDEE_DFCG'
        elif any(s == 'EN_ATTENTE_DO' for s in statuts):
            self.statut = 'EN_ATTENTE_DO'
        elif any(s == 'EN_ATTENTE_DFCG' for s in statuts):
            self.statut = 'EN_ATTENTE_DFCG'
        elif any(s == 'EN_ATTENTE_PRESIDENT' for s in statuts):
            self.statut = 'EN_ATTENTE_PRESIDENT'
        else:
            self.statut = 'EN_ATTENTE_DO'

        self.montant = self.total_demande()
        self.save(update_fields=['statut', 'montant'])

    def peut_valider(self, user):

        if user.role not in ['DO', 'DFCG', 'PRESIDENT']:
            return False
        return (
            (self.statut in ['EN_ATTENTE_DO', 'PARTIELLE'] and user.role == 'DO') or
            (self.statut in ['EN_ATTENTE_DFCG', 'PARTIELLE'] and user.role == 'DFCG') or
            (self.statut in ['EN_ATTENTE_PRESIDENT', 'PARTIELLE'] and user.role == 'PRESIDENT')
        )
    
    def valider(self, user, commentaire=None):
        if not self.peut_valider(user):
            raise ValueError("L'utilisateur n'a pas la permission de valider cette demande.")

        if self.statut in ['EN_ATTENTE_DO', 'PARTIELLE'] and user.role == 'DO':
            self.validee_par_do = user
            self.date_validation_do = timezone.now()
            self.commentaire_do = commentaire
            self.statut = 'EN_ATTENTE_DFCG'
            action = 'VALIDATION_DO'
            statut_article_cible = 'EN_ATTENTE_DFCG'
        elif self.statut in ['EN_ATTENTE_DFCG', 'PARTIELLE'] and user.role == 'DFCG':
            self.validee_par_dfcg = user
            self.date_validation_dfcg = timezone.now()
            self.commentaire_dfcg = commentaire
            if (self.montant or 0) <= 200000:
                self.statut = 'VALIDEE_DFCG'
                statut_article_cible = 'VALIDEE_DFCG'
            else:
                self.statut = 'EN_ATTENTE_PRESIDENT'
                statut_article_cible = 'EN_ATTENTE_PRESIDENT'
            action = 'VALIDATION_DFCG'
        elif self.statut in ['EN_ATTENTE_PRESIDENT', 'PARTIELLE'] and user.role == 'PRESIDENT':
            self.validee_par_president = user
            self.date_validation_president = timezone.now()
            self.commentaire_president = commentaire
            self.statut = 'VALIDEE_PRESIDENT'
            action = 'VALIDATION_PRESIDENT'
            statut_article_cible = 'VALIDEE_PRESIDENT'
        else:
            raise ValueError("Statut invalide pour la validation")
       
        if user.role == 'DO':
            articles_qs = self.articles.filter(statut_article='EN_ATTENTE_DO')
        elif user.role == 'DFCG':
            articles_qs = self.articles.filter(statut_article='EN_ATTENTE_DFCG')
        else:
            articles_qs = self.articles.all()
        articles_ids = list(articles_qs.values_list('id', flat=True))
        if articles_ids:
            articles_qs.update(statut_article=statut_article_cible, motif=commentaire or None)
            historiques_articles = [
                Historique(
                    demande=self,
                    article_id=article_id,
                    user=user,
                    action=action,
                    commentaire=commentaire
                )
                for article_id in articles_ids
            ]
            Historique.objects.bulk_create(historiques_articles)

        self.montant = self.total_demande()
        self.save()
        if user.role == 'DO':
            self.sync_statut_depuis_articles()
        
        
        Historique.objects.create(
            demande=self,
            user=user,
            action=action,
            commentaire=commentaire
        )
    
    def refuser(self, user, commentaire=None):
        """Refuse la demande"""
        if not self.peut_valider(user):
            raise ValueError("L'utilisateur n'a pas la permission de refuser cette demande.")

        self.date_rejet= timezone.now()
        if user.role == 'DO':
            self.statut = 'REFUSEE_DO'
            article_refus_statut = 'REFUSEE_DO'
            action = 'REFUS_DO'
            self.commentaire_do = commentaire
        elif user.role == 'DFCG':
            self.statut = 'REFUSEE_DFCG'
            article_refus_statut = 'REFUSEE_DFCG'
            action = 'REFUS_DFCG'
            self.commentaire_dfcg = commentaire
        elif user.role == 'PRESIDENT':
            self.statut = 'REFUSEE_PRESIDENT'
            article_refus_statut = 'REFUSEE_PRESIDENT'
            action = 'REFUS_PRESIDENT'
            self.commentaire_president = commentaire
        else:
            raise ValueError("Role non autorise pour le refus")

        self.save()

        self.articles.update(
            statut_article=article_refus_statut,
            motif=commentaire
        )

        articles_ids = list(self.articles.values_list('id', flat=True))
        if articles_ids:
            historiques_articles = [
                Historique(
                    demande=self,
                    article_id=article_id,
                    user=user,
                    action=action,
                    commentaire=commentaire
                )
                for article_id in articles_ids
            ]
            Historique.objects.bulk_create(historiques_articles)
        
        Historique.objects.create(
            demande=self,
            user=user,
            action=action,
            commentaire=commentaire
        )

    def marquer_a_reprendre(self, user, commentaire=None):
        """Passe explicitement une demande refusee en A_REPRENDRE (action du demandeur DG)."""
        if self.statut not in ['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT']:
            raise ValueError("Seule une demande refusee peut passer a A_REPRENDRE.")

        self.statut = 'A_REPRENDRE'
        self.save(update_fields=['statut'])

        articles_qs = self.articles.filter(
            statut_article__in=['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT']
        )
        articles_ids = list(articles_qs.values_list('id', flat=True))
        if articles_ids:
            articles_qs.update(statut_article='A_REPRENDRE')
            historiques_articles = [
                Historique(
                    demande=self,
                    article_id=article_id,
                    user=user,
                    action='REPRISE',
                    commentaire=commentaire
                )
                for article_id in articles_ids
            ]
            Historique.objects.bulk_create(historiques_articles)

        Historique.objects.create(
            demande=self,
            user=user,
            action='REPRISE',
            commentaire=commentaire
        )
        
    def get_prochain_validateur(self):
        """Retourne le role du prochain validateur"""
        if self.statut == 'EN_ATTENTE_DO':
            return 'DO'
        elif self.statut == 'EN_ATTENTE_DFCG':
            return 'DFCG'
        elif self.statut == 'EN_ATTENTE_PRESIDENT':
            return 'PRESIDENT'
        else:
            return None    
    
    def __str__(self):
        return f"Demande N°{self.id} - {self.user.prenom} {self.user.nom} - {self.statut}"

class DemandeArticle(models.Model):
    STATUT_ARTICLE_CHOICES = [
        ('EN_ATTENTE_DO', 'En attente DO'),
        ('REFUSEE_DO', 'Refusee par DO'),
        ('EN_ATTENTE_DFCG', 'En attente DFCG'),
        ('REFUSEE_DFCG', 'Refusee par DFCG'),
        ('VALIDEE_DFCG', 'Validee DFCG'),
        ('EN_ATTENTE_PRESIDENT', 'En attente President'),
        ('REFUSEE_PRESIDENT', 'Refusee par President'),
        ('VALIDEE_PRESIDENT', 'Validee President'),
        ('A_REPRENDRE', 'A reprendre'),
    ]

    demande = models.ForeignKey(DemandeAchat, on_delete=models.CASCADE, related_name='articles')
    nom_article = models.CharField(max_length=100)
    description= models.TextField(blank=True, null=True)
    quantite = models.PositiveIntegerField(default=1)
    prix_unitaire = models.DecimalField(max_digits=15, decimal_places=2)
    statut_article = models.CharField(max_length=25, choices=STATUT_ARTICLE_CHOICES, default='EN_ATTENTE_DO')
    motif = models.TextField(blank=True, null=True)
    create_at = models.DateTimeField(auto_now_add=True)
    update_at = models.DateTimeField(auto_now=True)
    
    prix_dg_initial = models.DecimalField(max_digits=15, decimal_places=2, default=0, help_text="Prix initial soumis par DG")
    prix_do_actuel = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True, help_text="Prix après modifications DO")
    
    class Meta:
        ordering=['id']
        
    
    def montant_total(self):
        
        prix = self.prix_do_actuel if self.prix_do_actuel is not None else self.prix_unitaire
        return self.quantite * prix
    
    def montant_gain(self):
        """Calcule le gain réalisé par le DO (prix DG - prix DO)"""
        if self.prix_do_actuel is None:
            return 0
        return self.quantite * (self.prix_unitaire - self.prix_do_actuel)

    def peut_valider(self, user):
        if user.role not in ['DO', 'DFCG', 'PRESIDENT']:
            return False
        return (
            (self.statut_article == 'EN_ATTENTE_DO' and user.role == 'DO') or
            (self.statut_article == 'EN_ATTENTE_DFCG' and user.role == 'DFCG') or
            (self.statut_article == 'EN_ATTENTE_PRESIDENT' and user.role == 'PRESIDENT')
        )

    def valider(self, user, commentaire=None):
        if not self.peut_valider(user):
            raise ValueError("Permission refusee pour valider cet article.")

        if user.role == 'DO':
            self.statut_article = 'EN_ATTENTE_DFCG'
            action = 'VALIDATION_DO'
        elif user.role == 'DFCG':
           
            montant_demande = self.demande.montant or 0
            if montant_demande <= 200000:
                self.statut_article = 'VALIDEE_DFCG'
            else:
                self.statut_article = 'EN_ATTENTE_PRESIDENT'
            action = 'VALIDATION_DFCG'
        else:  # PRESIDENT
            self.statut_article = 'VALIDEE_PRESIDENT'
            action = 'VALIDATION_PRESIDENT'

        self.motif = commentaire or None
        self.save(update_fields=['statut_article', 'motif', 'update_at'])
        Historique.objects.create(demande=self.demande, article=self, user=user, action=action, commentaire=commentaire)
        self.demande.sync_statut_depuis_articles()

    def rejeter(self, user, commentaire=None):
        if not self.peut_valider(user):
            raise ValueError("Permission refusee pour rejeter cet article.")

        if user.role == 'DO':
            self.statut_article = 'REFUSEE_DO'
            action = 'REFUS_DO'
        elif user.role == 'DFCG':
            self.statut_article = 'REFUSEE_DFCG'
            action = 'REFUS_DFCG'
        elif user.role == 'PRESIDENT':
            self.statut_article = 'REFUSEE_PRESIDENT'
            action = 'REFUS_PRESIDENT'
        else:
            raise ValueError("Role non autorise pour le refus de l'article.")

        self.motif = commentaire
        self.save(update_fields=['statut_article', 'motif', 'update_at'])
        Historique.objects.create(demande=self.demande, article=self, user=user, action=action, commentaire=commentaire)
        self.demande.sync_statut_depuis_articles()

    def marquer_a_reprendre(self, user, commentaire=None):
        if self.statut_article not in ['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT']:
            raise ValueError("Seul un article refuse peut passer a A_REPRENDRE.")

        self.statut_article = 'A_REPRENDRE'
        if commentaire is not None:
            self.motif = commentaire
        self.save(update_fields=['statut_article', 'motif', 'update_at'])
        

        Historique.objects.create(
            demande=self.demande,
            article=self,
            user=user,
            action='REPRISE',
            commentaire=commentaire
        )
        self.demande.sync_statut_depuis_articles()
    
    

# Md Historique
class Historique(models.Model):
    ACTIONS_CHOICES = [
        ('SOUMISSION', 'Soumission'),
        ('VALIDATION_DO', 'Validation DO'),
        ('REFUS_DO', 'Refus DO'),
        ('MODIFICATIONS_PRIX_DO', 'Modifications prix DO'),
        ('FICHIERS_JOINTS_DO', 'Fichiers joints DO'),
        ('VALIDATION_DFCG', 'Validation DFCG'),
        ('REFUS_DFCG', 'Refus DFCG'),
        ('VALIDATION_PRESIDENT', 'Validation Président'),
        ('REFUS_PRESIDENT', 'Refus Président'),
        ('GENERATION_BC', 'Génération Bon de Commande'),
        ('COMMENTAIRE', 'Commentaire'),
        ('REPRISE', 'Reprise'),
    ]
    
    demande = models.ForeignKey(DemandeAchat, on_delete=models.CASCADE, related_name='historiques')
    article= models.ForeignKey(DemandeArticle, on_delete=models.SET_NULL, related_name='historiques', null=True, blank=True)
    action = models.CharField(max_length=25, choices=ACTIONS_CHOICES)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    commentaire = models.TextField(blank=True, null=True)
    date_action = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-date_action']
        verbose_name = 'Historique'
        verbose_name_plural = 'Historiques'
    
    def __str__(self):
        return f"{self.action} - Demande #{self.demande.id} par {self.user.prenom} {self.user.nom}"


# Md Fournisseur    
class Fournisseur(models.Model):
    STATUT_CHOICES = [
        ('ACTIF', 'Actif'),
        ('INACTIF', 'Inactif'),
    ]
    
    nom_fournisseur = models.CharField(max_length=100)
    contact = models.CharField(max_length=100)
    mail = models.EmailField()
    adresse = models.TextField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='ACTIF')
    date_creation = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Fournisseur'
        verbose_name_plural = 'Fournisseurs'
    
    def __str__(self):
        return f"{self.nom_fournisseur} - {self.statut}"


# Md BonCommande 
class BonCommande(models.Model):
    STATUT_CHOICES = [
        ('ENGAGE', 'Engagé'),
        ('ANNULE', 'Annulé'),
    ]
    
    Moyent_PAIEMENT_CHOICES = [
        ('VIREMENT', 'Virement Bancaire'),
        ('CHEQUE', 'Chèque'),
        ('ESPECE', 'Espèce'),
        ('ORANGE_MONEY', 'Orange Money'),
        ('MTN_MONEY', 'MTN Money'),
        ('MOOV_MONEY', 'Moov Money'),
        ('WAVE', 'Wave'),
    ]
    
    ACHETEUR_ENDOSSATAIRE_CHOICES = [
        ('GROUP', 'Groupe LD HOLDINGS'),
        ('FILIALE', 'Filiale'),
    ]
    
    numero_bc = models.CharField(max_length=100, unique=True)
    demande = models.ForeignKey(DemandeAchat, on_delete=models.CASCADE, related_name='bons_commandes')
    fournisseur = models.ForeignKey(Fournisseur, on_delete=models.CASCADE)
    articles = models.ManyToManyField(DemandeArticle, related_name='bons_commandes', blank=True)
    date_generation = models.DateTimeField(auto_now_add=True)
    montant_total = models.DecimalField(max_digits=15, decimal_places=2)
    statut_bc = models.CharField(max_length=10, choices=STATUT_CHOICES, default='ENGAGE')
    genere_par = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bons_commandes_generes')
    chemin_pdf = models.CharField(max_length=255, blank=True, null=True)
    conditions_commerciales = models.TextField(blank=True, null=True)
    moyen_paiement = models.CharField(max_length=20, choices=Moyent_PAIEMENT_CHOICES, blank=True, null=True)
    delai_livraison= models.CharField(max_length=100, blank=True, null=True)
    adresse_livraison = models.TextField(blank=True, null=True)
    sous_total = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True)
    tva= models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True)
    acheteur_endossataire = models.CharField(max_length=10, choices=ACHETEUR_ENDOSSATAIRE_CHOICES, default='GROUP', help_text="Qui endosse la charge : Groupe LD HOLDINGS ou Filiale")
    #total_ttc =models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True)
    class Meta:
        verbose_name = 'Bon de Commande'
        verbose_name_plural = 'Bons de Commande'
        ordering = ['-date_generation']
    
    def __str__(self):
        return f"BC #{self.numero_bc} - Demande #{self.demande.id}"




# from django.db import models
# from django.utils import timezone



# # Md User

# class User(models.Model):
    
#     ROLES_CHOICES= [
#         ('EMPLOYE', 'Employé'),
#         ('DG','Directeur Général'),
#         ('DO', 'Directeur des Opérations'),
#         ('PRESIDENT', 'Président'),
        
#     ]
    
#     FILIALES_CHOICES= [
#         ('ENICAL', 'Enical'),
#         ('NEXTSKILLS', 'NextSkills'),
#         ('TELIGENX', 'Teligenx'),
#         ('FAGARAPARTNERS', 'FagaraPartners'),
#         ('PRESTIGIM', 'Prestigim'),
#         ('SINIPROPERTY', 'Siniproperty'),
        
#     ]
    
#     nom= models.CharField(max_length=100)
#     prenom= models.CharField(max_length=100)
#     email= models.EmailField(unique=True)
#     mot_de_passe= models.CharField (max_length=100)
#     role= models.CharField(max_length=20, choices=ROLES_CHOICES)
#     filiale= models.CharField(max_length=20, choices=FILIALES_CHOICES)
#     date_creation= models.DateTimeField(auto_now_add=True)
    
#     def __str__(self):
#         return f"{self.prenom} {self.nom} - {self.role} - {self.filiale}"
    
    
# # Md DemandeAchat   

# class DemandeAchat(models.Model):
    
#     URGENCE_CHOICES= [
#         ('URGENT', 'Urgent'),
#         ('TRES URGENT','Très Urgent'),
#         ('NORMAL', 'Normal'),
#     ]
    
#     STATUT_CHOICES= [
#        ('EN_ATTENTE_DG', 'En attente DG'),
#        ('EN_ATTENTE_DO','En attente DO'),
#        ('EN_ATTENTE_PRESIDENT', 'En attente Président'),
#        ('VALIDEE', 'Validée'),
#        ('REFUSEE', 'Refusée'),
       
#    ]
    
#     TYPE_ACHAT_CHOICES= [
#         ('FOURNITURES', 'Fournitures'),
#         ('MATERIEL', 'Matériel'),
#         ('AUTRES', 'Autres'),
#    ] 
    
#     user= models.ForeignKey(User, on_delete=models.CASCADE)
#     type_achat= models.CharField(max_length=20, choices=TYPE_ACHAT_CHOICES)
#     montant= models.DecimalField(max_digits=10, decimal_places=2)
#     urgence= models.CharField(max_length=20, choices=URGENCE_CHOICES)
#     description= models.TextField()
#     date_soumission= models.DateTimeField(auto_now_add=True)
#     status= models.CharField(max_length=30, choices=STATUT_CHOICES, default='EN_ATTENTE_DG')
#     commentaire= models.TextField(blank=True, null=True)
#     date_validation= models.DateTimeField(blank=True, null=True)
    
    
#     def peut_valider(self, user):
#         if self.status == 'EN_ATTENTE_DG' and user.role == 'DG':
#             return True
#         elif self.status == 'EN_ATTENTE_DO' and user.role == 'DO':
#             return True
#         elif self.status == 'EN_ATTENTE_PRESIDENT' and user.role == 'PRESIDENT':
#             return True
#         return False
     
    
#     def vaslider(self, user):
#         if not self.peut_valider(user):
#             raise ValueError("L'utilisateur n'a pas la permission de valider cette demande.")
        
#         if self.status == 'EN_ATTENTE_DG':
#             self.status = 'EN_ATTENTE_DO'
#         elif self.status == 'EN_ATTENTE_DO':
#             self.status = 'EN_ATTENTE_PRESIDENT'
#         elif self.status == 'EN_ATTENTE_PRESIDENT':
#             self.status = 'VALIDEE'
#             self.date_validation = timezone.now()
        
#         self.save()
        
#     def refuser(self, user, commentaire=None):
#      if not self.peut_valider(user):
#         raise Exception("Action non autorisée")

#         self.statut = 'REFUSEE'
#         self.commentaire = commentaire
#         self.date_validation = timezone.now()
#         self.save()

#         History.objects.create(
#             demand=self,
#             user=user,
#             action='REFUS',
#             commentaire=commentaire
#         )
 
        
#         Historique.objects.create(
#             demande=self,
#             user=user,
#             action='VALIDATION'
#         )
        
        
#     def __str__(self):
#         return f"Demande d'achat #{self.id} par {self.user.prenom} {self.user.nom} - Statut: {self.status}" 



# # Md Historique

# class Historique(models.Model):
#     ACTIONS_CHOICES= [
#         ('SOUMISSION', 'Soumission'),
#         ('VALIDATION', 'Validation'),
#         ('REFUS', 'Refus'),
#         ('COMMENTAIRE', 'Commentaire'),
#     ]
    
#     demande= models.ForeignKey(DemandeAchat, on_delete=models.CASCADE)
#     action= models.CharField(max_length=20, choices=ACTIONS_CHOICES)
#     user = models.ForeignKey(User, on_delete=models.CASCADE)
#     commantaire= models.TextField(blank=True, null=True)
#     date_action= models.DateTimeField(auto_now_add=True)
    
#     def __str__(self):
#         return f"Historique #{self.id} - Demande #{self.demande.id} - Action: {self.action} par {self.user.prenom} {self.user.nom}"

# # Md Fournisseur    

# class Fournisseur(models.Model):
#     STATUT_CHOICES= [
#         ('ACTIF', 'Actif'),
#         ('INACTIF','Inactif'),
#     ]
    
#     nom_fournisseur= models.CharField(max_length=100)
#     contact= models.CharField(max_length=100)
#     mail= models.EmailField()
#     adresse= models.TextField()
#     statut= models.CharField(max_length=20, choices=STATUT_CHOICES, default='ACTIF')
#     date_creation= models.DateTimeField(auto_now_add=True)
    
#     def __str__(self):
#         return f"Fournisseur: {self.nom_fournisseur} - Statut: {self.statut}"
    
#     # Md BonCommande 

# class BonCommande(models.Model):
#     STATUT_CHOICES = [
#         ('ENGAGE', 'Engagé'),
#         ('ANNULE', 'Annulé'),
#     ]
    
#     numero_bc= models.CharField(max_length=100, unique=True)
#     demande= models.ForeignKey(DemandeAchat, on_delete=models.CASCADE)
#     fournisseur= models.ForeignKey(Fournisseur, on_delete=models.CASCADE)
#     date_generation= models.DateTimeField(auto_now_add=True)
#     montant_total = models.DecimalField(max_digits=15, decimal_places=2)
#     statut_bc = models.CharField(max_length=10, choices=STATUT_CHOICES)
#     genere_par = models.ForeignKey(User, on_delete=models.CASCADE)
#     chemin_pdf = models.CharField(max_length=255, blank=True, null=True)
    
#     def __str__(self):
#         return f"Bon de Commande #{self.numero_bc}"
    