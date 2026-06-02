from django import forms
from django.forms import inlineformset_factory, BaseInlineFormSet
from .models import DemandeAchat, DemandeArticle, User, Historique, Fournisseur, BonCommande
from django.contrib.auth.hashers import make_password, check_password
from django.core.exceptions import ValidationError


#=========== User Form ========

class UserRegisterForm(forms.ModelForm):
    
    
    mot_de_passe= forms.CharField(
        widget= forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mot de passe',
             
        }),
        label='Mot de passe'
         
    )
     
    mot_de_passe_confirm= forms.CharField(
        widget= forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirmer le mot de passe',
                
        }),
        label='Confirmer le mot de passe'
    )
     
    class Meta:
        model= User
        fields= ['nom', 'prenom', 'email', 'mot_de_passe','role', 'filiale']
         
        widgets={
             
             
           'nom':forms.TextInput(attrs={'class':'form-control', 'placeholder':'Nom'}),
           'prenom':forms.TextInput(attrs={'class':'form-control','placeholder':'Prénom'}),
                  
           'email':forms.EmailInput(attrs={'class':'form-control','placeholder':'Email'}),
           'role':forms.Select(attrs={'class':'form-control'}),
           'filiale':forms.Select(attrs={'class':'form-control'}),
        }
         
        labels={
            
            'nom':'Nom',
            'prenom':'Prénom',
            'email':'Email',
            'mot_de_passe':'Mot de passe',
             
            'role':'Rôle',
            'filiale':'Filiale',
        }
    
    def clean(self):
        
        cleaned_data= super().clean()
        mot_de_passe= cleaned_data.get('mot_de_passe')
        mot_de_passe_confirm= cleaned_data.get('mot_de_passe_confirm')
        if mot_de_passe and mot_de_passe_confirm and mot_de_passe != mot_de_passe_confirm:
            raise ValidationError("Les mots de passe ne correspondent pas.")
        return cleaned_data 

    def clean_email(self):
        email= self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError("Cet email est déjà utilisé.")
        return email

    def save(self, commit=True):
        user= super().save(commit=False)
        user.mot_de_passe= make_password(self.cleaned_data['mot_de_passe'])
        if commit:
            user.save()
        return user

class UserLoginForm(forms.Form):
    
    email= forms.EmailField(
        widget= forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Email',
            'autofocus': True
            
        }),
        label='Email'
    )
    mot_de_passe = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mot de passe'
        }),
        label="Mot de passe"
    )
    

class UserUpdateForm(forms.ModelForm):
    
    class Meta:
        model = User
        fields = ['nom', 'prenom', 'email', 'role', 'filiale']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control'}),
            'prenom': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
            'filiale': forms.Select(attrs={'class': 'form-control'}),
        }


class ProfileUpdateForm(forms.ModelForm):
    mot_de_passe = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            # 'placeholder': 'Nouveau mot de passe',
            'autocomplete': 'new-password'
        }),
        label='Nouveau mot de passe',
        required=False
    )
    mot_de_passe_confirm = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            # 'placeholder': 'Confirmer le nouveau mot de passe',
            'autocomplete': 'new-password'
        }),
        label='Confirmer le mot de passe',
        required=False
    )
    current_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            # 'placeholder': 'Mot de passe actuel',
            'autocomplete': 'current-password'
        }),
        label='Mot de passe actuel',
        required=False
    )

    class Meta:
        model = User
        fields = ['nom', 'prenom', 'email']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control form-control-lg'}),
            'prenom': forms.TextInput(attrs={'class': 'form-control form-control-lg'}),
            'email': forms.EmailInput(attrs={'class': 'form-control form-control-lg'}),
        }

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            existing = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
            if existing.exists():
                raise ValidationError("Un autre compte utilise déjà cet email.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        mot_de_passe = cleaned_data.get('mot_de_passe')
        mot_de_passe_confirm = cleaned_data.get('mot_de_passe_confirm')
        current_password = cleaned_data.get('current_password')

        if mot_de_passe or mot_de_passe_confirm:
            if not mot_de_passe:
                self.add_error('mot_de_passe', "Veuillez saisir un nouveau mot de passe.")
            if not mot_de_passe_confirm:
                self.add_error('mot_de_passe_confirm', "Veuillez confirmer le nouveau mot de passe.")
            if mot_de_passe and mot_de_passe_confirm and mot_de_passe != mot_de_passe_confirm:
                self.add_error('mot_de_passe_confirm', "Les mots de passe ne correspondent pas.")
            if not current_password:
                self.add_error('current_password', "Le mot de passe actuel est requis pour modifier le mot de passe.")
            elif current_password and not check_password(current_password, self.instance.mot_de_passe):
                self.add_error('current_password', "Le mot de passe actuel est incorrect.")

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        mot_de_passe = self.cleaned_data.get('mot_de_passe')
        if mot_de_passe:
            user.mot_de_passe = make_password(mot_de_passe)
        if commit:
            user.save()
        return user


class DemandeAchatForm(forms.ModelForm):
    class Meta:
        model = DemandeAchat
        fields = [
            'type_achat',
            # 'urgence',
            'description',
            'designation',
            'origine_achat',
            'type_depense',
            'date_besoin',
            'devis',
        ]

        widgets = {
            'type_achat': forms.Select(attrs={'class': 'form-control', 'required': True}),
            'designation': forms.TextInput(attrs={
                'class': 'form-control',
                # 'placeholder': "Désignation de la demande",
                'required': True
            }),
            # 'urgence': forms.Select(attrs={'class': 'form-control', 'required': False}),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                # 'placeholder': "Description de la demande d'achat",
                'rows': 4,
                'required': True
            }),
            'origine_achat': forms.Select(attrs={'class': 'form-control', 'required': True}),
            'type_depense': forms.Select(attrs={'class': 'form-control', 'required': True}),
            'date_besoin': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'devis': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.jpg,.jpeg,.png'
            }),
        }

        labels = {
            'type_achat': "Type d'achat",
            'designation': "Désignation",
            # 'urgence': 'Urgence',
            'description': 'Description',
            'origine_achat': "Origine de l'achat",
            'type_depense': 'Type de dépense',
            'date_besoin': 'Date besoin',
            'devis': 'Devis (optionnel)',
        }

        help_texts = {
            'description': "Veuillez fournir une description détaillée de la demande d'achat.",
            'devis': "Formats acceptés: PDF, JPG, JPEG, PNG",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Choix explicite
        # urgence_choices = [('', '-- Choisir --')] + list(self.fields['urgence'].choices)
        # self.fields['urgence'].choices = urgence_choices
        # self.fields['urgence'].initial = ''

        origine_choices = [('', '-- Choisir --')] + list(self.fields['origine_achat'].choices)
        self.fields['origine_achat'].choices = origine_choices
        self.fields['origine_achat'].initial = ''

        depense_choices = [('', '-- Choisir --')] + list(self.fields['type_depense'].choices)
        self.fields['type_depense'].choices = depense_choices
        self.fields['type_depense'].initial = ''


class DemandeArticleForm(forms.ModelForm):
    class Meta:
        model = DemandeArticle
        fields = ['nom_article','description', 'quantite', 'prix_unitaire']
        widgets = {
            'nom_article': forms.TextInput(attrs={
                'class': 'form-control',
                # 'placeholder': "Nom de l'article",
                'required': True
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'required': False,
            }),
            'quantite': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'step': '1',
                'required': False
            }), 
            'prix_unitaire': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '0.01',
                'required': True
            }),
        }
        labels = {
            'nom_article': 'Article',
            'description': 'Description de l\'article (optionnel)',
            'quantite': 'Quantité',
            'prix_unitaire': 'Prix unitaire (FCFA)',
        }

    def clean_quantite(self):
        qte = self.cleaned_data.get('quantite')
        if qte is None or qte <= 0:
            raise ValidationError("La quantité doit être supérieure à zéro.")
        return qte

    def clean_prix_unitaire(self):
        pu = self.cleaned_data.get('prix_unitaire')
        if pu is None or pu <= 0:
            raise ValidationError("Le prix unitaire doit être supérieur à zéro.")
        
        if pu >= 10000000000000:  
            raise ValidationError("Le prix unitaire est trop élevé.")
        return pu


class BaseDemandeArticleFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        non_deleted = 0
        for form in self.forms:
            if not hasattr(form, 'cleaned_data'):
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            nom = form.cleaned_data.get('nom_article')
            description = form.cleaned_data.get('description')
            qte = form.cleaned_data.get('quantite')
            pu = form.cleaned_data.get('prix_unitaire')
            if nom and qte and pu:
                non_deleted += 1

        if non_deleted < 1:
            raise ValidationError("Ajoutez au moins un article à la demande.")


DemandeArticleFormSet = inlineformset_factory(
    DemandeAchat,
    DemandeArticle,
    form=DemandeArticleForm,
    formset=BaseDemandeArticleFormSet,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True
)

class ValidationDemandeForm(forms.Form):
    
    DECISION_CHOICES = [
        ('VALIDER', 'Valider la demande'),
        ('REFUSER', 'Refuser la demande'),
    ]
    
    decision = forms.ChoiceField(
        choices=DECISION_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        label="Décision",
        required=True
    )
    
    commentaire = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Ajoutez un commentaire pour justifier votre décision...'
        }),
        required=True,
        label="Commentaire"
    )
    
    def clean(self):
        cleaned_data = super().clean()
        commentaire = cleaned_data.get('commentaire')
        
        if not commentaire:
            raise ValidationError({
                'commentaire': 'Un commentaire est obligatoire pour cette validation.'
            })
        
        return cleaned_data       

class CommentaireDemandeForm(forms.Form):

    
    commentaire = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3
            # 'placeholder': 'Votre commentaire...'
        }),
        required=True,
        label="Commentaire"
    )
    

class FournisseurForm(forms.ModelForm):
    
    class Meta:
        model= Fournisseur
        fields=['nom_fournisseur', 'contact', 'mail', 'adresse', 'statut']
        
        widgets={
            'nom_fournisseur': forms.TextInput(attrs={'class':'form-control','required':True,'placeholder':'Nom du fournisseur'}),
            'contact': forms.TextInput(attrs={'class':'form-control','required':True,'placeholder':'Numéro de contact'}),
            'mail': forms.EmailInput(attrs={'class':'form-control','required':True,'placeholder':'Email du fournisseur'}),
            'adresse': forms.Textarea(attrs={'class':'form-control','required':True,'placeholder':'Adresse du fournisseur', 'rows':3}),
            'statut': forms.Select(attrs={'class':'form-control'}),
        }
        labels= {
            'nom_fournisseur':'Nom du fournisseur',
            'contact':'Contact',
            'mail':'Email',
            'adresse':'Adresse',
            'statut':'Statut',
        }    
        
    def clean_mail(self):
        mail = self.cleaned_data.get('mail')
        
        if self.instance.pk:
            if Fournisseur.objects.filter(mail=mail).exclude(pk=self.instance.pk).exists():
                raise ValidationError("Un fournisseur avec cet email existe déjà")
        else:
            if Fournisseur.objects.filter(mail=mail).exists():
                raise ValidationError("Un fournisseur avec cet email existe déjà")
        
        return mail 
    
class SelectFournisseurForm(forms.Form):
   
    fournisseur = forms.ModelChoiceField(
        queryset=Fournisseur.objects.filter(statut='ACTIF'),
        widget=forms.Select(attrs={
            'class': 'form-control',
            'required': True
        }),
        label="Sélectionnez un fournisseur",
        empty_label="-- Choisir un fournisseur --"
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Personnaliser l'affichage des fournisseurs
        self.fields['fournisseur'].label_from_instance = lambda obj: f"{obj.nom_fournisseur} - {obj.contact}"


class BonCommandeForm(forms.ModelForm):
    
    class Meta:
        model = BonCommande
        fields = [
            'fournisseur', 'montant_total', 'acheteur_endossataire',
            'conditions_commerciales', 'moyen_paiement', 'delai_livraison', 'adresse_livraison',
            'sous_total', 'tva'
        ]
        widgets = {
            'fournisseur': forms.Select(attrs={
                'class': 'form-control',
                'required': True
            }),
            'montant_total': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'required': True
            }),
            'conditions_commerciales': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                # 'placeholder': 'Ex: 30 jours fin de mois',
                'required': False
            }),
            'moyen_paiement': forms.RadioSelect(attrs={
                'class': 'form-check-input'
            }),
            'delai_livraison': forms.TextInput(attrs={
                'class': 'form-control',
                # 'placeholder': 'Ex: 7 jours',
                'required': False
            }),
            'adresse_livraison': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                # 'placeholder': 'Adresse de livraison',
                'required': False
            }),
            'sous_total': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'required': False
            }),
            'tva': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'required': False
            }),
            'acheteur_endossataire': forms.RadioSelect(attrs={
                'class': 'form-check-input'
            }),
        }
        
        labels = {
            'fournisseur': 'Fournisseur',
            'montant_total': 'Montant total (FCFA)',
            'conditions_commerciales': 'Conditions Commerciales',
            'moyen_paiement': 'Moyen de paiement',
            'delai_livraison': 'Delai de livraison',
            'adresse_livraison': 'Adresse de livraison',
            'sous_total': 'Sous-total (FCFA)',
            'tva': 'TVA (FCFA)',
            'acheteur_endossataire': 'Qui endosse la charge du BC',
        }
        
    def __init__(self, *args, demande=None, **kwargs):
        super().__init__(*args, **kwargs)
        
        
        self.fields['fournisseur'].queryset = Fournisseur.objects.filter(statut='ACTIF')
        
        
        if demande:
            self.fields['montant_total'].initial = demande.montant

class DemandeSearchForm(forms.Form):

    statut = forms.ChoiceField(
        choices=[('', 'Tous les statuts')] + DemandeAchat.STATUT_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    urgence = forms.ChoiceField(
        choices=[('', 'Toutes les urgences')] + DemandeAchat.URGENCE_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    type_achat = forms.ChoiceField(
        choices=[('', 'Tous les types')] + DemandeAchat.TYPE_ACHAT_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )    
    
    date_debut = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        }),
        label="Date début"
    )
    
    date_fin = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        }), 
        label="Date fin"
    )
    
    montant_min = forms.DecimalField(
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Min',
            'step': '0.01'
        }),
        label="Montant min (FCFA)"
    )
    
    montant_max = forms.DecimalField(
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Max',
            'step': '0.01'
        }),
        label="Montant max (FCFA)"
    )
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Rechercher dans la description...'
        }),
        label="Recherche"
    )
    
class FournisseurSearchForm(forms.Form):
    
    statut = forms.ChoiceField(
        choices=[('', 'Tous')] + Fournisseur.STATUT_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Rechercher un fournisseur...'
        }),
        label="Recherche"
    )


#=========== NEW FORMS FOR DFCG & DO WORKFLOW ========

class ValidationDFGForm(forms.Form):
    """Formulaire pour DFCG de valider/refuser une demande"""
    
    DECISION_CHOICES = [
        ('VALIDER', 'Valider la demande'),
        ('REFUSER', 'Refuser la demande'),
    ]
    
    decision = forms.ChoiceField(
        choices=DECISION_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        label="Décision DFCG",
        required=True
    )
    
    commentaire = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Ajoutez un commentaire pour justifier votre décision...'
        }),
        required=True,
        label="Commentaire DFCG"
    )
    
    def clean(self):
        cleaned_data = super().clean()
        commentaire = cleaned_data.get('commentaire')
        
        if not commentaire:
            raise ValidationError({
                'commentaire': 'Un commentaire est obligatoire pour cette validation.'
            })
        
        return cleaned_data


class FileUploadForm(forms.ModelForm):
    """Formulaire pour DO de joindre les fichiers (conditionnel selon montant)"""

    class Meta:
        model = DemandeAchat
        fields = ['offre_1', 'offre_2', 'offre_3', 'fiche_notation', 'closes_fournisseurs', 'facture']
        widgets = {
            'offre_1': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.docx,.doc,.xlsx,.xls,.jpg,.jpeg,.png'
            }),
            'offre_2': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.docx,.doc,.xlsx,.xls,.jpg,.jpeg,.png'
            }),
            'offre_3': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.docx,.doc,.xlsx,.xls,.jpg,.jpeg,.png'
            }),
            'fiche_notation': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.docx,.doc,.xlsx,.xls,.jpg,.jpeg,.png'
            }),
            'closes_fournisseurs': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.docx,.doc,.xlsx,.xls,.jpg,.jpeg,.png'
            }),
            'facture': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.jpg,.jpeg,.png'
            }),
        }

    def __init__(self, *args, **kwargs):
        self.demande = kwargs.pop('demande', None)
        super().__init__(*args, **kwargs)
        self.fields['facture'].required = True
        self.fields['facture'].widget.attrs['required'] = 'required'

        for field_name in ['offre_1', 'offre_2', 'offre_3', 'fiche_notation', 'closes_fournisseurs']:
            if self.demande and self.demande.montant >= 10000000:
                self.fields[field_name].required = True
                self.fields[field_name].widget.attrs['required'] = 'required'
            else:
                self.fields[field_name].required = False
                self.fields[field_name].widget.attrs.pop('required', None)

    def clean(self):
        cleaned_data = super().clean()
        required_fields = [
            ('facture', 'La facture', 'La facture est obligatoire'),
        ]

        if self.demande and self.demande.montant >= 10000000:
            required_fields.extend([
                ('offre_1', 'Offre 1', 'Offre 1 est obligatoire pour un montant >= 10M'),
                ('offre_2', 'Offre 2', 'Offre 2 est obligatoire pour un montant >= 10M'),
                ('offre_3', 'Offre 3', 'Offre 3 est obligatoire pour un montant >= 10M'),
                ('fiche_notation', 'La fiche de notation', 'La fiche de notation est obligatoire pour un montant >= 10M'),
                ('closes_fournisseurs', 'Les closes fournisseurs', 'Les closes fournisseurs sont obligatoires pour un montant >= 10M'),
            ])

        for field_name, _, error_message in required_fields:
            field_value = cleaned_data.get(field_name)
            current_value = getattr(self.instance, field_name, None) if self.instance else None
            if not field_value and not current_value:
                self.add_error(field_name, error_message)

        return cleaned_data


class DemandeArticleEditForm(forms.ModelForm):
    """Formulaire pour DO de modifier les prix des articles"""
    
    class Meta:
        model = DemandeArticle
        fields = ['nom_article', 'description', 'quantite', 'prix_unitaire', 'prix_do_actuel']
        
        widgets = {
            'nom_article': forms.TextInput(attrs={
                'class': 'form-control',
                'readonly': True  
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'readonly': True 
            }),
            'quantite': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'step': '1',
                'readonly': True  
            }),
            'prix_unitaire': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '0.01',
                'readonly': True  
            }),
            'prix_do_actuel': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '0.01',
                'required': True,
                'placeholder': 'Nouveau prix DO'
            }),
        }
        
        labels = {
            'nom_article': 'Article',
            'description': 'Description',
            'quantite': 'Quantité',
            'prix_unitaire': 'Prix DG initial (FCFA)',
            'prix_do_actuel': 'Prix DO modifié (FCFA)',
        }
    
    def clean_prix_do_actuel(self):
        prix = self.cleaned_data.get('prix_do_actuel')
        if prix is not None and prix < 0:
            raise ValidationError("Le prix ne peut pas être négatif")
        # Vérifier que le prix n'a pas plus de 13 chiffres avant la virgule
        if prix is not None and prix >= 10000000000000:  # 10 trillions
            raise ValidationError("Le prix est trop élevé.")
        return prix
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Afficher le prix DG initial comme readonly
        if self.instance.prix_unitaire:
            self.fields['prix_unitaire'].initial = self.instance.prix_unitaire


class DemandeEditFormDO(forms.ModelForm):
    """Formulaire pour DO de modifier la demande et voir les montants"""
    
    class Meta:
        model = DemandeAchat
        fields = []  # Pas de champs directs, on utilise un formset pour les articles
        
    def __init__(self, *args, demande=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.demande = demande