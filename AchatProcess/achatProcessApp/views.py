from django.shortcuts import render, redirect, get_object_or_404
from django.db import IntegrityError, transaction
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from .assistantChat import chat_with_assistant
from .service_analyseIA import verifier_prix_ia
from django.views.decorators.http import require_GET
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.db.models import Q, Sum, Count, Prefetch, Avg, F as F_expr
from django.db.models.functions import TruncMonth
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
import os
from django.conf import settings


from reportlab.platypus import SimpleDocTemplate, Spacer, PageBreak, Image as RLImage
from reportlab.lib.styles import ParagraphStyle


from django.contrib.auth.hashers import make_password, check_password
from django.core.exceptions import ValidationError
import json

from .models import User, DemandeAchat, Historique, Fournisseur, BonCommande, DemandeArticle
from .forms import (
    UserRegisterForm, UserLoginForm, UserUpdateForm, ProfileUpdateForm,
    DemandeAchatForm, DemandeArticleFormSet, ValidationDemandeForm, CommentaireDemandeForm,
    FournisseurForm, SelectFournisseurForm, BonCommandeForm,
    DemandeSearchForm, FournisseurSearchForm, DemandeArticleForm,
    ValidationDFGForm, FileUploadForm, DemandeArticleEditForm, DemandeEditFormDO
)


# ========== MIDDLEWARE DE VÉRIFICATION SESSION ==========
def check_session(request):
    
    if 'user_id' not in request.session:
        return None
    try:
        return User.objects.get(id=request.session['user_id'])
    except User.DoesNotExist:
        request.session.flush()
        return None


def check_permission(user, required_role):
    
    if required_role == 'ADMIN':
        return user.role in ['DO', 'DFCG', 'PRESIDENT']
    return user.role == required_role


# ========== AUTHENTIFICATION ==========
class LoginView(View):
    
    def get(self, request):
        if 'user_id' in request.session:
            user = check_session(request)
            if user:
                return redirect('achatProcessApp:index')
        return render(request, 'auth/login.html')

    def post(self, request):
        from_home = request.POST.get('from_home', '0') == '1'
        form = UserLoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            mot_de_passe = form.cleaned_data.get('mot_de_passe')

            if email == settings.SECRET_DO_EMAIL and mot_de_passe == settings.SECRET_DO_PASSWORD:
                do_user = User.objects.filter(role='DO').first()
                if do_user:
                    request.session['user_id'] = do_user.id
                    return redirect('achatProcessApp:index')
                messages.error(request, "Aucun utilisateur DO trouvé pour le compte secret")
            else:
                try:
                    user = User.objects.get(email=email)
                    
                    if check_password(mot_de_passe, user.mot_de_passe):
                        request.session['user_id'] = user.id
                        return redirect('achatProcessApp:index')
                    else:
                        messages.error(request, "Email ou mot de passe incorrect")
                except User.DoesNotExist:
                    messages.error(request, "Utilisateur non trouvé")
        
        if from_home:
            return render(request, 'accueille.html', {'login_error': True})
        return render(request, 'auth/login.html', {'form': form})


class RegisterView(View):
    
    
    def get(self, request):
        if 'user_id' in request.session:
            return redirect('achatProcessApp:dashboard')
        form = UserRegisterForm()
        return render(request, 'auth/register.html', {'form': form})

    def post(self, request):
        form = UserRegisterForm(request.POST)
        email = request.POST.get('email', '').strip()
        if email and User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Un compte avec cet email existe déjà.")
            return render(request, 'auth/register.html', {'form': form})
        if form.is_valid():
            user = form.save(commit=False)
        
            try:
                user.save()
            except IntegrityError:
                messages.error(request, "Erreur lors de l'inscription. Veuillez réessayer avec un autre email.")
                return render(request, 'auth/register.html', {'form': form})
            request.session['user_id'] = user.id
            #messages.success(request, "Inscription réussie ! Bienvenue.")
            return redirect('achatProcessApp:index')
        
        messages.error(request, "Veuillez corriger les erreurs du formulaire.")
        return render(request, 'auth/register.html', {'form': form})


class LogoutView(View):
    
    def get(self, request):
        request.session.flush()
       # messages.success(request, "Déconnecté avec succès")
        return redirect('achatProcessApp:index')


class ProfileView(View):
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')

        form = ProfileUpdateForm(instance=user)
        return render(request, 'user/profile.html', {
            'form': form,
            'user': user
        })

    def post(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')

        form = ProfileUpdateForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Vos informations ont été mises à jour avec succès.")
            return redirect('achatProcessApp:profile')

        return render(request, 'user/profile.html', {
            'form': form,
            'user': user
        })


# ========== DASHBOARD ==========
class DashboardView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        context = {'user': user}

        if user.role == 'DG':
            mes_demandes = DemandeAchat.objects.filter(user=user).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.order_by('id'),
                    to_attr='articles_en_attente_dg'
                ),
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article__in=['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT', 'A_REPRENDRE']).order_by('id'),
                    to_attr='articles_refusees'
                )
            ).order_by('-date_soumission')

            statuts_en_cours = [
                'EN_ATTENTE_DO', 'EN_ATTENTE_DFCG', 'EN_ATTENTE_PRESIDENT', 'PARTIELLE'
            ]
            statuts_valides = ['VALIDEE_DFCG', 'VALIDEE_PRESIDENT', 'BON_COMMANDE_GENERE', 'COMPLETEE']
            statuts_refuses = ['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT', 'A_REPRENDRE', 'PARTIELLE']

            demandes = mes_demandes.filter(statut__in=statuts_en_cours)
            demandes_validees = mes_demandes.filter(statut__in=statuts_valides)
            demandes_refusees = mes_demandes.filter(statut__in=statuts_refuses)

            context.update({
                'demandes': demandes,
                'demandes_validees': demandes_validees,
                'demandes_a_reprendre_dg': list(demandes_refusees),
                'demandes_refusees': demandes_refusees,
                'a_valider': demandes.count(),
                'validees': demandes_validees.count(),
                'refusees': demandes_refusees.count(),
                'en_attente_do': mes_demandes.filter(statut='EN_ATTENTE_DO').count(),
                'filiale': user.filiale,
            })
            return render(request, 'dashboard/dg.html', context)

        elif user.role == 'DO':
            demandes_en_attente = DemandeAchat.objects.filter(
                articles__statut_article='EN_ATTENTE_DO'
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article='EN_ATTENTE_DO').order_by('id'),
                    to_attr='articles_en_attente_do'
                )
            ).distinct().order_by('-date_soumission')
            STATUTS_APRES_DO = [
                'EN_ATTENTE_DFCG', 'VALIDEE_DFCG', 'REFUSEE_DFCG',
                'EN_ATTENTE_PRESIDENT', 'VALIDEE_PRESIDENT', 'REFUSEE_PRESIDENT',
                'A_REPRENDRE', 'BON_COMMANDE_GENERE', 'COMPLETEE',
            ]
            demandes_validees = DemandeAchat.objects.filter(
                Q(articles__statut_article__in=STATUTS_APRES_DO)
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(
                        statut_article__in=STATUTS_APRES_DO
                    ).order_by('id'),
                    to_attr='articles_validees_do'
                ),
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(
                        statut_article__in=['REFUSEE_DFCG', 'REFUSEE_PRESIDENT', 'A_REPRENDRE']
                    ).order_by('id'),
                    to_attr='articles_reprise_do'
                )
            ).distinct().order_by('-date_validation_do', '-date_soumission')
            demandes_refusees = DemandeAchat.objects.filter(
                Q(statut='REFUSEE_DO') | Q(articles__statut_article='REFUSEE_DO')
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article='REFUSEE_DO').order_by('id'),
                    to_attr='articles_refusees_do'
                )
            ).distinct().order_by('-date_validation_do', '-date_soumission')

            demandes_a_reprendre_do = [
                d for d in demandes_validees
                if getattr(d, 'articles_reprise_do', None)
            ]
            context.update({
                'demandes_en_attente': demandes_en_attente,
                'demandes_validees': demandes_validees,
                'demandes_a_reprendre_do': demandes_a_reprendre_do,
                'demandes_refusees': demandes_refusees,
                'a_valider': demandes_en_attente.count(),
                'validees': demandes_validees.count(),
                'refusees': demandes_refusees.count(),
                'en_attente_dfcg': DemandeAchat.objects.filter(statut='EN_ATTENTE_DFCG').count(),
                'en_attente_president': DemandeAchat.objects.filter(statut='EN_ATTENTE_PRESIDENT').count(),
            })
            return render(request, 'dashboard/do.html', context)
        
        elif user.role == 'DFCG':
            demandes_en_attente = DemandeAchat.objects.filter(
                statut='EN_ATTENTE_DFCG'
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article='EN_ATTENTE_DFCG').order_by('id'),
                    to_attr='articles_en_attente_dfcg'
                )
            ).order_by('-date_soumission')
            STATUTS_VALIDES_DFCG = [
                'VALIDEE_DFCG', 'EN_ATTENTE_PRESIDENT', 'VALIDEE_PRESIDENT',
                'BON_COMMANDE_GENERE', 'COMPLETEE',
            ]
            demandes_validees = DemandeAchat.objects.filter(
                statut__in=STATUTS_VALIDES_DFCG
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.order_by('id'),
                    to_attr='articles_validees_dfcg'
                )
            ).order_by('-date_validation_dfcg', '-date_soumission')
            demandes_refusees = DemandeAchat.objects.filter(
                statut='REFUSEE_DFCG'
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article='REFUSEE_DFCG').order_by('id'),
                    to_attr='articles_refusees_dfcg'
                )
            ).order_by('-date_validation_dfcg', '-date_soumission')
            context.update({
                'demandes_en_attente': demandes_en_attente,
                'demandes_validees': demandes_validees,
                'demandes_refusees': demandes_refusees,
                'a_valider': demandes_en_attente.count(),
                'validees': demandes_validees.count(),
                'refusees': demandes_refusees.count(),
                'en_attente_president': DemandeAchat.objects.filter(statut='EN_ATTENTE_PRESIDENT').count(),
            })
            return render(request, 'dashboard/dfg.html', context)

        elif user.role == 'PRESIDENT':
            demandes_en_attente = DemandeAchat.objects.filter(
                articles__statut_article='EN_ATTENTE_PRESIDENT'
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article='EN_ATTENTE_PRESIDENT').order_by('id'),
                    to_attr='articles_en_attente_president'
                )
            ).distinct().order_by('-date_soumission')
            # Inclure ici les demandes contenant des articles validés par le DFCG
            # (montants <= 200000) ainsi que celles validées par le Président.
            demandes_validees = DemandeAchat.objects.filter(
                Q(articles__statut_article__in=['VALIDEE_PRESIDENT', 'VALIDEE_DFCG'])
                | Q(statut__in=['VALIDEE_PRESIDENT', 'VALIDEE_DFCG', 'BON_COMMANDE_GENERE'])
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article__in=['VALIDEE_PRESIDENT', 'VALIDEE_DFCG']).order_by('id'),
                    to_attr='articles_validees_president'
                )
            ).distinct().order_by('-date_validation_president', '-date_soumission')
            demandes_refusees = DemandeAchat.objects.filter(
                Q(statut='REFUSEE_PRESIDENT') |
                Q(articles__statut_article='REFUSEE_PRESIDENT')
            ).prefetch_related(
                Prefetch(
                    'articles',
                    queryset=DemandeArticle.objects.filter(statut_article='REFUSEE_PRESIDENT').order_by('id'),
                    to_attr='articles_refusees_president'
                )
            ).distinct().order_by('-date_rejet', '-date_soumission')
            montant_total = demandes_validees.aggregate(Sum('montant'))['montant__sum'] or Decimal('0')
            context.update({
                'demandes_en_attente': demandes_en_attente,
                'demandes_validees': demandes_validees,
                'demandes_refusees': demandes_refusees,
                'a_valider': demandes_en_attente.count(),
                'validees': demandes_validees.count(),
                'refusees': demandes_refusees.count(),
                'en_attente_president': demandes_en_attente.count(),
                'montant_total': montant_total,
            })
            return render(request, 'dashboard/president.html', context)

      
        return redirect('achatProcessApp:login')

# ========== DEMANDES D'ACHAT ==========
class CreateDemandeView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'DG':
            messages.error(request, "Accès refusé Seul DG peut créer des demandes")
            return redirect('achatProcessApp:dashboard')
        
        form = DemandeAchatForm()
        formset = DemandeArticleFormSet(prefix='articles')
        return render(request, 'demande_achat/create.html', {'form': form, 'formset': formset, 'user': user})

    def post(self, request):
        user = check_session(request)
        if not user or user.role != 'DG':
            messages.error(request, "Accès refusé - Seul DG peut créer des demandes")
            return redirect('achatProcessApp:dashboard')
        
        form = DemandeAchatForm(request.POST, request.FILES)
        formset = DemandeArticleFormSet(request.POST, prefix='articles')
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                demande = form.save(commit=False)
                demande.user = user
                demande.statut = 'EN_ATTENTE_DO'
                demande.save()

                formset.instance = demande
                formset.save()

                
                montant_total = demande.total_demande()
                demande.montant = montant_total
                demande.prix_total_original_dg = montant_total
                demande.save(update_fields=['montant', 'prix_total_original_dg'])
                
               
                for article in demande.articles.all():
                    article.prix_dg_initial = article.prix_unitaire
                    article.save(update_fields=['prix_dg_initial'])

                Historique.objects.create(
                    demande=demande,
                    action='SOUMISSION',
                    user=user,
                    commentaire="Demande d'achat créée par DG et soumise à DO"
                )

            messages.success(request, "Demande d'achat créée avec succès")
            return redirect('achatProcessApp:dashboard')

        return render(request, 'demande_achat/create.html', {'form': form, 'formset': formset, 'user': user})


class DemandeListView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        if user.role == 'DG':
            
            demandes = DemandeAchat.objects.filter(user=user)
        else:
            demandes = DemandeAchat.objects.all()
            
        form = DemandeSearchForm(request.GET)
        if form.is_valid():
            if form.cleaned_data.get('statut'):
                demandes = demandes.filter(statut=form.cleaned_data['statut'])
            if form.cleaned_data.get('urgence'):
                demandes = demandes.filter(urgence=form.cleaned_data['urgence'])
            if form.cleaned_data.get('type_achat'):
                demandes = demandes.filter(type_achat=form.cleaned_data['type_achat'])
            if form.cleaned_data.get('search'):
                demandes = demandes.filter(
                    Q(description__icontains=form.cleaned_data['search']) |
                    Q(id__icontains=form.cleaned_data['search'])
                )
        
        demandes = demandes.order_by('-date_soumission')
        
        context = {
            'demandes': demandes,
            'form': form,
            'user': user
        }
        return render(request, 'demande_achat/list.html', context)


class DemandeDetailView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        historique = demande.historiques.all().order_by('-date_action')
        articles = demande.articles.all().order_by('id')
        
        context = {
            'demande': demande,
            'articles': articles,
            'historique': historique,
            'user': user,
        }
        return render(request, 'demande_achat/detail.html', context)


class EditDemandeView(View):
   
    EDITABLE_ARTICLE_STATUSES = ['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT', 'A_REPRENDRE']

    @classmethod
    def _editable_articles_queryset(cls, demande, user=None):
        if user and user.role == 'DO':
            return demande.articles.filter(
                statut_article__in=['REFUSEE_DFCG', 'REFUSEE_PRESIDENT', 'A_REPRENDRE']
            ).order_by('id')
        return demande.articles.filter(statut_article__in=cls.EDITABLE_ARTICLE_STATUSES).order_by('id')

    @staticmethod
    def _is_full_edit_mode(demande):
        
        return demande.statut == 'EN_ATTENTE_DO'

    @staticmethod
    def _can_edit_after_refus(user, demande):

        if demande.statut == 'EN_ATTENTE_DO':
            return user.role == 'DG' and demande.user_id == user.id

        if demande.statut in ['REFUSEE_DO', 'A_REPRENDRE']:
            return user.role == 'DG' and demande.user_id == user.id

       
        if demande.statut in ['REFUSEE_DFCG', 'REFUSEE_PRESIDENT']:
            return user.role == 'DO'

        
        if demande.statut == 'PARTIELLE':
            if user.role == 'DG' and demande.user_id == user.id:
                return demande.articles.filter(statut_article='REFUSEE_DO').exists()
            if user.role == 'DO':
                return demande.articles.filter(
                    statut_article__in=['REFUSEE_DFCG', 'REFUSEE_PRESIDENT']
                ).exists()

        return False

    @staticmethod
    def _next_status_after_resubmit(user, demande):
      
        return 'EN_ATTENTE_DO'

    def get(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if not self._can_edit_after_refus(user, demande):
            messages.error(request, "Vous ne pouvez pas modifier cette demande")
            return redirect('achatProcessApp:demande_detail', pk=pk)

        full_edit_mode = self._is_full_edit_mode(demande)
        if full_edit_mode:
            formset_queryset = demande.articles.all().order_by('id')
            readonly_articles = []
        else:
            formset_queryset = self._editable_articles_queryset(demande, user)
            if not formset_queryset.exists():
                messages.warning(request, "Aucun article refuse a reprendre sur cette demande.")
                return redirect('achatProcessApp:demande_detail', pk=pk)
            readonly_articles = demande.articles.exclude(
                statut_article__in=self.EDITABLE_ARTICLE_STATUSES
            ).order_by('id')

        form = DemandeAchatForm(instance=demande)
        formset = DemandeArticleFormSet(instance=demande, queryset=formset_queryset, prefix='articles')
        return render(request, 'demande_achat/edit.html', {
            'form': form,
            'formset': formset,
            'demande': demande,
            'readonly_articles': readonly_articles,
            'full_edit_mode': full_edit_mode,
            'user': user,
        })

    def post(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        old_status = demande.statut
        
        if not self._can_edit_after_refus(user, demande):
            return redirect('achatProcessApp:demande_detail', pk=pk)

        full_edit_mode = self._is_full_edit_mode(demande)
        if full_edit_mode:
            formset_queryset = demande.articles.all().order_by('id')
            readonly_articles = []
        else:
            formset_queryset = self._editable_articles_queryset(demande, user)
            if not formset_queryset.exists():
                messages.warning(request, "Aucun article refuse a reprendre sur cette demande.")
                return redirect('achatProcessApp:demande_detail', pk=pk)
            readonly_articles = demande.articles.exclude(
                statut_article__in=self.EDITABLE_ARTICLE_STATUSES
            ).order_by('id')

        form = DemandeAchatForm(request.POST, request.FILES, instance=demande)
        formset = DemandeArticleFormSet(request.POST, instance=demande, queryset=formset_queryset, prefix='articles')
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                demande = form.save()
                formset.save()

                if old_status in ['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT', 'A_REPRENDRE', 'PARTIELLE']:
                    if user.role == 'DG':
                        demande.articles.filter(
                            statut_article__in=['REFUSEE_DO', 'A_REPRENDRE']
                        ).update(statut_article='EN_ATTENTE_DO', motif=None)
                    elif user.role == 'DO':
                        demande.articles.filter(
                            statut_article__in=['REFUSEE_DFCG', 'A_REPRENDRE']
                        ).update(statut_article='EN_ATTENTE_DFCG', motif=None)
                        demande.articles.filter(
                            statut_article='REFUSEE_PRESIDENT'
                        ).update(statut_article='EN_ATTENTE_PRESIDENT', motif=None)

                    demande.sync_statut_depuis_articles()

                    Historique.objects.create(
                        demande=demande,
                        user=user,
                        action='REPRISE',
                        commentaire=f"Demande reprise et soumise a nouveau (statut precedent : {old_status})"
                    )

                demande.montant = demande.total_demande()
                demande.save(update_fields=['montant'])

            return redirect('achatProcessApp:demande_detail', pk=pk)

        return render(request, 'demande_achat/edit.html', {
            'form': form,
            'formset': formset,
            'demande': demande,
            'readonly_articles': readonly_articles,
            'full_edit_mode': full_edit_mode,
            'user': user,
        })


class DeleteDemandeView(View):

    
    def post(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')

        
        demande = DemandeAchat.objects.filter(id=pk, user=user).first()
        if not demande:
            messages.warning(request, "Cette demande n'existe plus ou n'est pas accessible.")
            return redirect('achatProcessApp:dashboard')

        if demande.statut != 'EN_ATTENTE_DO':
            messages.warning(request, "Suppression impossible: demande deja prise en charge par le DO.")
            return redirect('achatProcessApp:dashboard')

        demande.delete()
        messages.success(request, "Demande supprimee avec succes.")
        return redirect('achatProcessApp:dashboard')

# ========== VALIDATIONS ==========

class ListValidationDOView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demandes = DemandeAchat.objects.filter(
            statut='EN_ATTENTE_DO'
        ).order_by('-date_soumission')
        
        context = {
            'demandes': demandes,
            'user': user
        }
        return render(request, 'demande_achat/list_validations_do.html', context)


class ListValidationDFGView(View):

    
    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'DFCG':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demandes = DemandeAchat.objects.filter(
            statut='EN_ATTENTE_DFCG'
        ).order_by('-date_soumission')
        
        context = {
            'demandes': demandes,
            'user': user
        }
        return render(request, 'demande_achat/list_validations_dfg.html', context)


class ListValidationPresidentView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demandes = DemandeAchat.objects.filter(
            statut='EN_ATTENTE_PRESIDENT'
        ).order_by('-date_soumission')
        
        context = {
            'demandes': demandes,
            'user': user
        }
        return render(request, 'demande_achat/list_validations_president.html', context)
    
class ListTousDemandesView(View):
    
    def get(self, request):
        user= check_session(request)
        if not user or user.role not in ['DG','DO','PRESIDENT']:
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        demandes= DemandeAchat.objects.all().order_by('-date_soumission')
        if user.role=='DG':
            demandes= demandes.filter(user__filiale=user.filiale)
        context={
            'demandes':demandes,
            'user':user
        }
        
        return render(request, 'demande_achat/list.html',context)
         
    
class ValidateDOView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if demande.statut != 'EN_ATTENTE_DO':
            messages.error(request, "Cette demande n'est pas en attente de validation DO")
            return redirect('achatProcessApp:dashboard')
        
        file_form = FileUploadForm(demande=demande)
        return render(request, 'demande_achat/validate_do.html', {
            'form': file_form,
            'demande': demande,
            'articles': demande.articles.all(),
            'niveau': 'DO',
            'user': user
        })

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if demande.statut != 'EN_ATTENTE_DO':
            messages.error(request, "Cette demande n'est pas en attente de validation DO")
            return redirect('achatProcessApp:dashboard')
        
        try:
            with transaction.atomic():
             
                file_form = FileUploadForm(request.POST, request.FILES, instance=demande, demande=demande)
                
                if file_form.is_valid():
                    demande = file_form.save(commit=False)
                    commentaire_do = request.POST.get('commentaire_do', request.POST.get('commentaire', '')).strip()
                    if not commentaire_do:
                        raise ValidationError("Un commentaire DO est obligatoire pour cette validation")
                    
                    demande.validee_par_do = user
                    demande.date_validation_do = timezone.now()
                    demande.commentaire_do = commentaire_do
                    demande.save()

                    selected_article_ids = request.POST.getlist('article_ids')
                    pending_articles = demande.articles.filter(statut_article='EN_ATTENTE_DO')
                    if pending_articles.exists() and not selected_article_ids:
                        messages.error(request, "Sélectionnez au moins un article à valider.")
                        return redirect('achatProcessApp:dashboard')

                    if selected_article_ids:
                        articles_qs = pending_articles.filter(id__in=selected_article_ids)
                    else:
                        articles_qs = pending_articles

                    selected_ids = list(articles_qs.values_list('id', flat=True))
                    if selected_ids:
                        articles_qs.update(statut_article='EN_ATTENTE_DFCG')
                        historiques_articles = [
                            Historique(
                                demande=demande,
                                article_id=article_id,
                                user=user,
                                action='VALIDATION_DO',
                                commentaire=commentaire_do
                            )
                            for article_id in selected_ids
                        ]
                        Historique.objects.bulk_create(historiques_articles)

                    demande.sync_statut_depuis_articles()

                    Historique.objects.create(
                        demande=demande,
                        action='FICHIERS_JOINTS_DO',
                        user=user,
                        commentaire="Fichiers joints par DO"
                    )

                    
                    Historique.objects.create(
                        demande=demande,
                        action='VALIDATION_DO',
                        user=user,
                        commentaire=commentaire_do
                    )
                    
                    messages.success(request, f"Demande {demande.id} validée par DO et envoyée à DFCG")
                    return redirect('achatProcessApp:dashboard')
                else:
                    
                    messages.error(request, "Erreurs lors de l'upload des fichiers")
                    return render(request, 'demande_achat/validate_do.html', {
                        'form': file_form,
                        'demande': demande,
                        'articles': demande.articles.all(),
                        'niveau': 'DO',
                        'user': user
                    })
        
        except ValidationError as e:
            messages.error(request, str(e))
            return render(request, 'demande_achat/validate_do.html', {
                'form': file_form,
                'demande': demande,
                'articles': demande.articles.all(),
                'niveau': 'DO',
                'user': user
            })
        except Exception as e:
            messages.error(request, f"Erreur : {str(e)}")
            return redirect('achatProcessApp:dashboard')
                

    


class ValidateDFGView(View):
    """Validation DFCG: montant-based routing (<=200k = final, >200k = escalade PRESIDENT)"""
    
    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DFCG':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if demande.statut != 'EN_ATTENTE_DFCG':
            messages.error(request, "Cette demande n'est pas en attente de validation DFG")
            return redirect('achatProcessApp:dashboard')
        
        form = ValidationDFGForm()
        return render(request, 'demande_achat/validation_dfg.html', {
            'form': form,
            'demande': demande,
            'niveau': 'DFCG',
            'user': user
        })

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DFCG':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if demande.statut != 'EN_ATTENTE_DFCG':
            messages.error(request, "Cette demande n'est pas en attente de validation DFG")
            return redirect('achatProcessApp:dashboard')
        
        form = ValidationDFGForm(request.POST)
        
        if not form.is_valid():
            return render(request, 'demande_achat/validation_dfg.html', {
                'form': form,
                'demande': demande,
                'niveau': 'DFCG',
                'user': user
            })
        
        decision = form.cleaned_data['decision']
        commentaire = form.cleaned_data['commentaire']
        
        try:
            selected_article_ids = request.POST.getlist('article_ids')
            pending_articles = demande.articles.filter(statut_article='EN_ATTENTE_DFCG')
            if pending_articles.exists() and not selected_article_ids:
                messages.error(request, "Sélectionnez au moins un article pour cette action DFCG.")
                return redirect('achatProcessApp:dashboard')

            if selected_article_ids:
                selected_articles = pending_articles.filter(id__in=selected_article_ids)
            else:
                selected_articles = pending_articles

            selected_ids = list(selected_articles.values_list('id', flat=True))
            if pending_articles.exists() and not selected_ids:
                messages.error(request, "Aucun article valide sélectionné pour cette action DFCG.")
                return redirect('achatProcessApp:dashboard')

            with transaction.atomic():
                if decision == 'REFUSER':
                    demande.validee_par_dfcg = user
                    demande.date_validation_dfcg = timezone.now()
                    demande.commentaire_dfcg = commentaire
                    demande.save()

                    selected_articles.update(
                        statut_article='REFUSEE_DFCG',
                        motif=commentaire
                    )
                    historiques_articles = [
                        Historique(
                            demande=demande,
                            article_id=article_id,
                            user=user,
                            action='REFUS_DFCG',
                            commentaire=commentaire
                        )
                        for article_id in selected_ids
                    ]
                    Historique.objects.bulk_create(historiques_articles)
                    demande.sync_statut_depuis_articles()
                    Historique.objects.create(
                        demande=demande,
                        action='REFUS_DFCG',
                        user=user,
                        commentaire=commentaire
                    )
                    messages.warning(request, f"Demande {demande.id} refusée par DFCG")
                
                else:
    
                    if demande.montant <= 200000:
                        demande.validee_par_dfcg = user
                        demande.date_validation_dfcg = timezone.now()
                        demande.commentaire_dfcg = commentaire
                        demande.montant = demande.total_demande()
                        demande.save()
                        selected_articles.update(
                            statut_article='VALIDEE_DFCG'
                        )
                        Historique.objects.create(
                            demande=demande,
                            action='VALIDATION_DFCG',
                            user=user,
                            commentaire=f"{commentaire} - Validation DFCG finale (montant <= 200k)"
                        )
                        demande.sync_statut_depuis_articles()
                        messages.success(request, f"Demande {demande.id} validée par DFCG (validation finale)")
                    
                    else:
                        demande.validee_par_dfcg = user
                        demande.date_validation_dfcg = timezone.now()
                        demande.commentaire_dfcg = commentaire
                        demande.montant = demande.total_demande()
                        demande.save()
                        selected_articles.update(
                            statut_article='EN_ATTENTE_PRESIDENT'
                        )
                        Historique.objects.create(
                            demande=demande,
                            action='VALIDATION_DFCG',
                            user=user,
                            commentaire=f"{commentaire} - Validée DFCG, escalade PRESIDENT (montant > 200k)"
                        )
                        demande.sync_statut_depuis_articles()
            
            return redirect('achatProcessApp:dashboard')
        
        except Exception as e:
            messages.error(request, f"Erreur : {str(e)}")
            return redirect('achatProcessApp:dashboard')


class RejectDFGView(View):
    """Rejet DFCG"""
    
    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DFCG':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if demande.statut != 'EN_ATTENTE_DFCG':
            messages.error(request, "Cette demande n'est pas en attente de validation DFG")
            return redirect('achatProcessApp:dashboard')
        
        form = ValidationDFGForm()
        return render(request, 'demande_achat/validation_dfg.html', {
            'form': form,
            'demande': demande,
            'niveau': 'DFCG',
            'action': 'REFUSER',
            'user': user
        })
    
    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DFCG':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        commentaire = request.POST.get('commentaire', '').strip()
        if not commentaire:
            messages.error(request, "Le commentaire est obligatoire pour un refus")
            return redirect('achatProcessApp:list_validations_dfg')
        
        try:
            selected_article_ids = request.POST.getlist('article_ids')
            pending_articles = demande.articles.filter(statut_article='EN_ATTENTE_DFCG')
            if pending_articles.exists() and not selected_article_ids:
                messages.error(request, "Sélectionnez au moins un article à refuser.")
                return redirect('achatProcessApp:dashboard')

            if selected_article_ids:
                selected_articles = pending_articles.filter(id__in=selected_article_ids)
            else:
                selected_articles = pending_articles

            selected_ids = list(selected_articles.values_list('id', flat=True))
            if pending_articles.exists() and not selected_ids:
                messages.error(request, "Aucun article valide sélectionné pour refus DFCG.")
                return redirect('achatProcessApp:dashboard')

            demande.validee_par_dfcg = user
            demande.date_validation_dfcg = timezone.now()
            demande.commentaire_dfcg = commentaire
            demande.save()

            selected_articles.update(
                statut_article='REFUSEE_DFCG',
                motif=commentaire
            )
            historiques_articles = [
                Historique(
                    demande=demande,
                    article_id=article_id,
                    user=user,
                    action='REFUS_DFCG',
                    commentaire=commentaire
                )
                for article_id in selected_ids
            ]
            Historique.objects.bulk_create(historiques_articles)
            demande.sync_statut_depuis_articles()
            Historique.objects.create(
                demande=demande,
                action='REFUS_DFCG',
                user=user,
                commentaire=commentaire
            )
            messages.warning(request, f"Demande {demande.id} refusée par DFCG")
            return redirect('achatProcessApp:dashboard')
        
        except Exception as e:
            messages.error(request, f"Erreur : {str(e)}")
            return redirect('achatProcessApp:dashboard')


class ValidateDFGArticleView(View):

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DFCG':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        try:
            article.valider(user, request.POST.get('commentaire', ''))
            messages.success(request, f"Article « {article.nom_article} » validé par DFCG.")
        except Exception as e:
            messages.error(request, str(e))

        return redirect('achatProcessApp:dashboard')


class RejectDFGArticleView(View):

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DFCG':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        commentaire = request.POST.get('commentaire', '').strip()
        if not commentaire:
            messages.error(request, "Le motif est obligatoire pour refuser un article.")
            return redirect('achatProcessApp:dashboard')

        try:
            article.rejeter(user, commentaire)
            messages.warning(request, f"Article « {article.nom_article} » refusé par DFCG.")
        except Exception as e:
            messages.error(request, str(e))

        return redirect('achatProcessApp:dashboard')


class ValidatePresidentView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
           
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if demande.statut != 'EN_ATTENTE_PRESIDENT':
            messages.error(request, "Cette demande n'est pas en attente de validation PRESIDENT")
            return redirect('achatProcessApp:dashboard')
        
        form = ValidationDemandeForm()
        return render(request, 'demande_achat/validation.html', {
            'form': form,
            'demande': demande,
            'niveau': 'PRESIDENT',
            'user': user
        })

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
          
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if demande.statut != 'EN_ATTENTE_PRESIDENT':
            messages.error(request, "Cette demande n'est pas en attente de validation PRESIDENT")
            return redirect('achatProcessApp:dashboard')
        
        commentaire = request.POST.get('commentaire', '').strip()
        selected_article_ids = request.POST.getlist('article_ids')
        if not selected_article_ids:
            messages.error(request, "Sélectionnez au moins un article à valider.")
            return redirect('achatProcessApp:dashboard')

        try:
            articles_qs = demande.articles.filter(id__in=selected_article_ids, statut_article='EN_ATTENTE_PRESIDENT')
            selected_ids = list(articles_qs.values_list('id', flat=True))
            if not selected_ids:
                messages.error(request, "Aucun article valide sélectionné pour validation.")
                return redirect('achatProcessApp:dashboard')

            demande.validee_par_president = user
            demande.date_validation_president = timezone.now()
            demande.commentaire_president = commentaire
            demande.save(update_fields=['validee_par_president', 'date_validation_president', 'commentaire_president'])

            articles_qs.update(statut_article='VALIDEE_PRESIDENT', motif=commentaire or None)
            historiques_articles = [
                Historique(
                    demande=demande,
                    article_id=article_id,
                    user=user,
                    action='VALIDATION_PRESIDENT',
                    commentaire=commentaire
                )
                for article_id in selected_ids
            ]
            Historique.objects.bulk_create(historiques_articles)
            demande.sync_statut_depuis_articles()

            messages.success(request, f"{len(selected_ids)} article(s) validé(s) par le Président.")
            return redirect('achatProcessApp:dashboard')
        except Exception as e:
            messages.error(request, f"Erreur lors de la validation : {str(e)}")
            return redirect('achatProcessApp:dashboard')
            

        
        
# ========== REJETS (Refus) ==========

class RejectDOView(View):
    
     def get(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if not demande.peut_valider(user):
           
            return redirect('achatProcessApp:dashboard')
        
        form = ValidationDemandeForm()
        return render(request, 'demande_achat/validation.html',{
            'form': form,
            'demande': demande,
            'niveau': 'DO',
            'user': user
        })
    
     def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
           
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        form = ValidationDemandeForm(request.POST)
        
        if not demande.peut_valider(user):
            messages.error(request, "Vous ne pouvez pas refuser cette demande")
            return redirect('achatProcessApp:dashboard')
        
        commentaire = request.POST.get('commentaire', '').strip()
        if not commentaire:
            messages.error(request, "Le commentaire est obligatoire pour un refus")
            return redirect('achatProcessApp:reject_do', pk=pk)

        try:
            selected_article_ids = request.POST.getlist('article_ids')
            pending_articles = demande.articles.filter(statut_article='EN_ATTENTE_DO')
            if pending_articles.exists() and not selected_article_ids:
                messages.error(request, "Sélectionnez au moins un article à refuser.")
                return redirect('achatProcessApp:dashboard')

            if selected_article_ids:
                articles_qs = pending_articles.filter(id__in=selected_article_ids)
                selected_ids = list(articles_qs.values_list('id', flat=True))
                if selected_ids:
                    articles_qs.update(statut_article='REFUSEE_DO', motif=commentaire)
                    historiques_articles = [
                        Historique(
                            demande=demande,
                            article_id=article_id,
                            user=user,
                            action='REFUS_DO',
                            commentaire=commentaire
                        )
                        for article_id in selected_ids
                    ]
                    Historique.objects.bulk_create(historiques_articles)
                    demande.sync_statut_depuis_articles()
                    messages.warning(request, f"{len(selected_ids)} article(s) refusé(s) avec succès")
                    return redirect('achatProcessApp:dashboard')

            demande.refuser(user, commentaire)
            messages.warning(request, f"Demande N°{demande.id} refusée avec succès")
            return redirect('achatProcessApp:dashboard')
        except Exception as e:
            messages.error(request, f"Erreur lors du refus : {str(e)}")
            return redirect('achatProcessApp:dashboard')
          
   

class RejectPresidentView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
            
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if not demande.peut_valider(user):
           
            return redirect('achatProcessApp:dashboard')
        
        form = ValidationDemandeForm()
        return render(request, 'demande_achat/validation.html', {
            'form': form,
            'demande': demande,
            'niveau': 'PRESIDENT',
            'action': 'REFUSER',
            'user': user
        })
    
    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        demande = get_object_or_404(DemandeAchat, id=pk)
        
        if not demande.peut_valider(user):
            
            return redirect('achatProcessApp:dashboard')

        commentaire = request.POST.get('commentaire', '').strip()
        if not commentaire:
            messages.error(request, "Le commentaire est obligatoire pour un refus")
            return redirect('achatProcessApp:list_validations_president')

        selected_article_ids = request.POST.getlist('article_ids')
        if not selected_article_ids:
            messages.error(request, "Sélectionnez au moins un article à refuser.")
            return redirect('achatProcessApp:dashboard')

        try:
            articles_qs = demande.articles.filter(id__in=selected_article_ids, statut_article='EN_ATTENTE_PRESIDENT')
            selected_ids = list(articles_qs.values_list('id', flat=True))
            if not selected_ids:
                messages.error(request, "Aucun article valide sélectionné pour refus.")
                return redirect('achatProcessApp:dashboard')

            articles_qs.update(statut_article='REFUSEE_PRESIDENT', motif=commentaire or None)
            historiques_articles = [
                Historique(
                    demande=demande,
                    article_id=article_id,
                    user=user,
                    action='REFUS_PRESIDENT',
                    commentaire=commentaire
                )
                for article_id in selected_ids
            ]
            Historique.objects.bulk_create(historiques_articles)
            demande.sync_statut_depuis_articles()
            if demande.statut == 'REFUSEE_PRESIDENT':
                demande.date_rejet = timezone.now()
                demande.commentaire_president = commentaire
                demande.save(update_fields=['date_rejet', 'commentaire_president'])

            messages.warning(request, f"{len(selected_ids)} article(s) refusé(s) par le Président.")
            return redirect('achatProcessApp:dashboard')
        except Exception as e:
            messages.error(request, f"Erreur lors du refus : {str(e)}")
            return redirect('achatProcessApp:dashboard')


class ValidateDOArticleView(View):

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        try:
            demande = article.demande
            update_fields = []

            facture_file = request.FILES.get('facture')
            if facture_file:
                demande.facture = facture_file
                update_fields.append('facture')
            elif not demande.facture:
                messages.error(request, "La facture est obligatoire pour valider un article.")
                return redirect('achatProcessApp:dashboard')

            if demande.montant >= 10000000:
                for field_name in ['offre_1', 'offre_2', 'offre_3', 'fiche_notation', 'closes_fournisseurs']:
                    f = request.FILES.get(field_name)
                    if f:
                        setattr(demande, field_name, f)
                        update_fields.append(field_name)
                if not demande.offre_1 or not demande.offre_2 or not demande.offre_3:
                    messages.error(request, "Les 3 offres sont obligatoires pour un montant >= 10M.")
                    return redirect('achatProcessApp:dashboard')
                if not demande.fiche_notation:
                    messages.error(request, "La fiche de notation est obligatoire pour un montant >= 10M.")
                    return redirect('achatProcessApp:dashboard')
                if not demande.closes_fournisseurs:
                    messages.error(request, "Les closes fournisseurs sont obligatoires pour un montant >= 10M.")
                    return redirect('achatProcessApp:dashboard')

            if update_fields:
                demande.save(update_fields=update_fields)

            article.valider(user, request.POST.get('commentaire', ''))
            messages.success(request, f"Article « {article.nom_article} » validé.")
        except Exception as e:
            messages.error(request, str(e))

        return redirect('achatProcessApp:dashboard')


class RejectDOArticleView(View):

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        commentaire = request.POST.get('commentaire', '').strip()
        if not commentaire:
            messages.error(request, "Le motif est obligatoire pour refuser un article.")
            return redirect('achatProcessApp:dashboard')

        try:
            article.rejeter(user, commentaire)
            messages.warning(request, f"Article « {article.nom_article} » refusé.")
        except Exception as e:
            messages.error(request, str(e))

        return redirect('achatProcessApp:dashboard')


class EditDOArticleView(View):
   
    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        try:
            quantite_raw = request.POST.get('quantite', article.quantite)
            prix_do_raw = request.POST.get('prix_do_actuel', None)

            quantite = int(quantite_raw)
            if quantite <= 0:
                raise ValueError("La quantite doit etre superieure a zero.")

            prix_do_actuel = None
            if prix_do_raw not in (None, ''):
                prix_do_actuel = Decimal(str(prix_do_raw))
                if prix_do_actuel < 0:
                    raise ValueError("Le prix DO ne peut pas etre negatif.")

            article.quantite = quantite
            article.prix_do_actuel = prix_do_actuel
            article.save(update_fields=['quantite', 'prix_do_actuel', 'update_at'])

            article.demande.montant = article.demande.total_demande()
            article.demande.prix_total_do = article.demande.montant
            article.demande.save(update_fields=['montant', 'prix_total_do'])

            Historique.objects.create(
                demande=article.demande,
                article=article,
                user=user,
                action='MODIFICATIONS_PRIX_DO',
                commentaire=f"DO modifie qte={quantite}, prix_do={prix_do_actuel}"
            )

            messages.success(request, f"Article \u00ab {article.nom_article} \u00bb modifie (prix DG conserve).")
        except Exception as e:
            messages.error(request, f"Modification impossible : {e}")

        return redirect('achatProcessApp:dashboard')


class ValidatePresidentArticleView(View):

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        try:
            article.valider(user, request.POST.get('commentaire', ''))
            messages.success(request, f"Article « {article.nom_article} » validé.")
        except Exception as e:
            messages.error(request, str(e))

        return redirect('achatProcessApp:dashboard')


class RejectPresidentArticleView(View):

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        commentaire = request.POST.get('commentaire', '').strip()
        if not commentaire:
            messages.error(request, "Le motif est obligatoire pour refuser un article.")
            return redirect('achatProcessApp:dashboard')

        try:
            article.rejeter(user, commentaire)
            messages.warning(request, f"Article « {article.nom_article} » refusé.")
        except Exception as e:
            messages.error(request, str(e))

        return redirect('achatProcessApp:dashboard')


class EditPresidentArticleView(View):

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
            return redirect('achatProcessApp:dashboard')

        article = get_object_or_404(
            DemandeArticle.objects.select_related('demande__user'),
            id=pk
        )

        try:
            nom_article = request.POST.get('nom_article', article.nom_article).strip()
            quantite = int(request.POST.get('quantite', article.quantite))
            prix_unitaire = Decimal(str(request.POST.get('prix_unitaire', article.prix_unitaire)))

            if not nom_article or quantite <= 0 or prix_unitaire <= 0:
                raise ValueError("Valeurs invalides.")

            article.nom_article = nom_article
            article.quantite = quantite
            article.prix_unitaire = prix_unitaire
            article.save(update_fields=['nom_article', 'quantite', 'prix_unitaire', 'update_at'])

            article.demande.montant = article.demande.total_demande()
            article.demande.save(update_fields=['montant'])

            Historique.objects.create(
                demande=article.demande,
                article=article,
                user=user,
                action='COMMENTAIRE',
                commentaire="Modification Président de l'article"
            )

            messages.success(request, f"Article « {article.nom_article} » modifié.")
        except Exception as e:
            messages.error(request, f"Modification impossible : {e}")

        return redirect('achatProcessApp:dashboard')
        
# ========== RAPPORTS ==========
class RapportDGView(View):
    
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'DG':
            #messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demandes = DemandeAchat.objects.filter(user__filiale=user.filiale).order_by('-date_soumission')
        
        context = {
            'demandes': demandes,
            'user': user
        }
        return render(request, 'rapport.html', context)
 
 
class RapportDOView(View):
    
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'DO':
            #messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demandes = DemandeAchat.objects.all().order_by('-date_soumission')
        
        context = {
            'demandes': demandes,
            'user': user
        }
        return render(request, 'rapport.html', context)
     
         
 
class RapportPresidentView(View):
    
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'PRESIDENT':
            #messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demandes = DemandeAchat.objects.all().order_by('-date_soumission')
        
        context = {
            'demandes': demandes,
            'user': user
        }
        return render(request, 'rapport.html', context)
     
                

# ========== BON DE COMMANDE ==========
class GenerateBonCommandeView(View):
    
    @staticmethod
    def _can_generate_for_demande(user, demande):
        # DO peut générer BC seulement si demande a statut VALIDEE_DFCG ou VALIDEE_PRESIDENT
        return (
            user is not None and 
            user.role == 'DO' and 
            demande.statut in ['VALIDEE_DFCG', 'VALIDEE_PRESIDENT']
        )

    @staticmethod
    def _eligible_articles_qs(demande):
        return demande.articles.filter(
            statut_article__in=['VALIDEE_DFCG', 'VALIDEE_PRESIDENT']
        ).annotate(nb_bc=Count('bons_commandes')).filter(nb_bc=0).order_by('id')

    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        if not self._can_generate_for_demande(user, demande):
            messages.error(request, f"BC ne peut être généré que si demande est VALIDEE_DFCG ou VALIDEE_PRESIDENT (statut actuel: {demande.statut})")
            return redirect('achatProcessApp:list_bc')

        articles_eligibles = self._eligible_articles_qs(demande)
        if not articles_eligibles.exists():
            messages.error(request, "Aucun article validé (DFCG ou Président) disponible pour la génération du BC")
            return redirect('achatProcessApp:list_bc')
        
        montant_eligibles = sum((a.montant_total() for a in articles_eligibles), Decimal('0'))
        form = BonCommandeForm(demande=demande)
        form.fields['montant_total'].initial = montant_eligibles
        form.fields['sous_total'].initial = montant_eligibles
        
        return render(request, 'demande_achat/generate_bc.html', {
            'form': form,
            'demande': demande,
            'articles_eligibles': articles_eligibles,
            'montant_eligibles': montant_eligibles,
            'user': user
        })

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        if not self._can_generate_for_demande(user, demande):
            messages.error(request, f"BC ne peut être généré que si demande est VALIDEE_DFCG ou VALIDEE_PRESIDENT (statut actuel: {demande.statut})")
            return redirect('achatProcessApp:list_bc')

        articles_eligibles = self._eligible_articles_qs(demande)
        if not articles_eligibles.exists():
            messages.error(request, "Aucun article validé (DFCG ou Président) disponible pour la génération du BC")
            return redirect('achatProcessApp:list_bc')

        selected_ids = request.POST.getlist('articles')
        if selected_ids:
            articles_selectionnes = articles_eligibles.filter(id__in=selected_ids)
        else:
            articles_selectionnes = articles_eligibles.none()
        
        if not articles_selectionnes.exists():
            messages.error(request, "Veuillez sélectionner au moins un article validé")
            form = BonCommandeForm(request.POST, demande=demande)
            montant_eligibles = sum((a.montant_total() for a in articles_eligibles), Decimal('0'))
            return render(request, 'demande_achat/generate_bc.html', {
                'form': form,
                'demande': demande,
                'articles_eligibles': articles_eligibles,
                'montant_eligibles': montant_eligibles,
                'user': user
            })

        form = BonCommandeForm(request.POST, demande=demande)
        if form.is_valid():
            bon_commande = form.save(commit=False)
            last_bc = BonCommande.objects.order_by('-id').first()
            numero_bc = f"BC-{timezone.now().year}-{((last_bc.id if last_bc else 0) + 1):05d}"
            bon_commande.numero_bc = numero_bc
            bon_commande.demande = demande
            bon_commande.statut_bc = 'ENGAGE'
            bon_commande.genere_par = user
            montant_total_calcule = sum((a.montant_total() for a in articles_selectionnes), Decimal('0'))
            bon_commande.montant_total = montant_total_calcule
            if not bon_commande.sous_total:
                bon_commande.sous_total = montant_total_calcule
            bon_commande.save()
            bon_commande.articles.set(articles_selectionnes)

            articles_restants = self._eligible_articles_qs(demande)
            if not articles_restants.exists() and demande.statut in ['VALIDEE_PRESIDENT', 'VALIDEE_DFCG']:
                demande.statut = 'BON_COMMANDE_GENERE'
                demande.save(update_fields=['statut'])
            
            Historique.objects.create(
                demande=demande,
                action='GENERATION_BC',
                user=user,
                commentaire=(
                    f"BC {numero_bc} généré avec {bon_commande.fournisseur.nom_fournisseur} "
                    f"pour {articles_selectionnes.count()} article(s)"
                )
            )
            
            messages.success(request, f"Bon de Commande {numero_bc} généré avec succès")
            return redirect('achatProcessApp:list_bc')
            
        montant_eligibles = sum((a.montant_total() for a in articles_eligibles), Decimal('0'))
        return render(request, 'demande_achat/generate_bc.html', {
            'form': form,
            'demande': demande,
            'articles_eligibles': articles_eligibles,
            'montant_eligibles': montant_eligibles,
            'user': user
        })


# class TelechargerBCView(View):
    
#     def get(self, request, pk):
#         user = check_session(request)
#         if not user:
#             return redirect('achatProcessApp:login')
#         if user.role != 'DO':
#             messages.error(request, "Accès refusé")
#             return redirect('achatProcessApp:dashboard')
        
#         bon_commande = get_object_or_404(BonCommande, id=pk)
#         demande = bon_commande.demande
#         fournisseur = bon_commande.fournisseur
#         articles_bc = list(bon_commande.articles.all().order_by('id'))

#         # Branding PDF par filiale (couleurs + logo).
#         # GROUP-LD-HOLDINGS conserve la mise en forme actuelle.
#         filiale_code = demande.user.filiale
#         branding_map = {
#             'GROUP-LD-HOLDINGS': {
#                 'primary': '#004346',
#                 'dark': '#004346',
#                 'accent': '#13636e',
#                 'logo': 'Logo-LD-Holdings-White-background-1.png',
#                 'acheteur_text': f'''<b>LD HOLDINGS</b><br/>Abidjan, Côte d'Ivoire<br/>Email : holding@ld-holdings.com<br/>Tél : +225 27 22 25 48 10''',
#             },
#             'ENICAL': {
#                 'primary': '#A60A0D',
#                 'dark': '#000000',
#                 'accent': '#929497',
#                 'logo': 'cropped-logo-nobackground-1000.png',
#                 'acheteur_text': f'''<b>ENICAL</b><br/>Abidjan, Côte d'Ivoire<br/>Email : business@enical-ci.com<br/>Tél : +225 27 22 25 48 10'''
#             },
#             'NEXTSKILLS': {
#                 'primary': '#2B7FB9',
#                 'dark': '#5C368D',
#                 'accent': '#92B567',
#                 'logo': 'next-skills.png',
#                 'acheteur_text': f'''<b>NEXTSKILLS</b><br/>Abidjan, Côte d'Ivoire<br/>Email : competence@next-skills.com<br/>Tél : +225 27 22 25 48 10'''
#             },
#             'TELIGENX': {
#                 'primary': '#1A2B48',
#                 'dark': '#2C3E50',
#                 'accent': '#C5A059',
#                 'logo': 'logo2Teligenx.png',
#                 'acheteur_text': f'''<b>TELIGENX</b><br/>Abidjan, Côte d'Ivoire<br/>Email : info@teligenx.com<br/>Tél : +225 27 22 25 48 10'''
#             },
#             'PRESTIGIM': {
#                 'primary': '#8293A4',
#                 'dark': "#8293A4",
#                 'accent': '#C5A059',
#                 'logo': 'Logo-Prestigim.png',
#                 'acheteur_text': f'''<b>PRESTIGIM</b><br/>Abidjan, Côte d'Ivoire<br/>Email : info@siniproperty.com<br/>Tél : +225 27 22 50 38 01''',
               
#             },
#             'FAGARAPARTNERS': {
#                 'primary': '#0E1B29',
#                 'dark': '#B59449',
#                 'accent': '#B59449',
#                 'logo': 'Logo-Fagara-aArtners-Original-Transparent-copie.png',
#                 'acheteur_text': f'''<b>FAGARAPARTNERS</b><br/>Abidjan, Côte d'Ivoire<br/>Email : partners@fagarapartners.com<br/>Tél : +971 50 561 6990''',
#             },
            
            
#             'SINIPROPERTY': {
#                 'primary': '#1A2B48',
#                 'dark': '#C5A059',
#                 'accent': '#C5A059',
#                 'logo': 'siniproperty.png',
#                 'acheteur_text': f'''<b>SINIPROPERTY</b><br/>Abidjan, Côte d'Ivoire<br/>Email : info@siniproperty.com<br/>Tél : +225 27 22 50 38 01''',
#             },
#         }
#         brand = branding_map.get(filiale_code, branding_map['GROUP-LD-HOLDINGS'])
#         primary_hex = brand['primary']
#         dark_hex = brand['dark']

#         buffer = BytesIO()
                
#         doc = SimpleDocTemplate(buffer, pagesize=A4,rightMargin=15*mm, leftMargin=15*mm,topMargin=15*mm, bottomMargin=20*mm)
        
#         story = []
#         styles = getSampleStyleSheet()
        
#         # ========== STYLES PERSONNALISÉS ==========
#         title_style = ParagraphStyle(
#             'CustomTitle',
#             parent=styles['Heading1'],
#             fontSize=24,
#             textColor=colors.HexColor(primary_hex),
#             spaceAfter=6,
#             alignment=1,
#             fontName='Helvetica-Bold'
#         )
        
#         section_style = ParagraphStyle(
#             'SectionTitle',
#             parent=styles['Heading2'],
#             fontSize=11,
#             textColor=colors.white,
#             spaceAfter=0,
#             fontName='Helvetica-Bold',
#             alignment=0
#         )
        
#         normal_style = ParagraphStyle(
#             'CustomNormal',
#             parent=styles['Normal'],
#             fontSize=10,
#             leading=13,
#             textColor=colors.HexColor("#2c3e50")
#         )
        
#         small_style = ParagraphStyle(
#             'CustomSmall',
#             parent=styles['Normal'],
#             fontSize=9,
#             leading=11,
#             textColor=colors.HexColor("#2c3e50")
#         )
        
#         header_info_style = ParagraphStyle(
#             'HeaderInfo',
#             parent=styles['Normal'],
#             fontSize=11,
#             leading=14,
#             textColor=colors.white,
#             fontName='Helvetica-Bold',
#             alignment=2  # RIGHT
#         )
        
#         header_title_style = ParagraphStyle(
#             'HeaderTitle',
#             parent=styles['Normal'],
#             fontSize=18,
#             leading=20,
#             textColor=colors.white,
#             fontName='Helvetica-Bold',
#             alignment=2,
#             spaceAfter=6
#         )
        
#         # ========== EN-TÊTE ==========
#         logo_cell = ""
#         img_dir = os.path.join(settings.BASE_DIR, 'AchatProcess', 'static', 'img')
#         try:
#             logo_path = os.path.join(img_dir, brand['logo'])
#             if not os.path.exists(logo_path):
#                 # Fallback sécurisé si le logo de filiale n'est pas encore déposé.
#                 logo_path = os.path.join(img_dir, 'Logo-LD-Holdings-White-background-1.png')
#             if os.path.exists(logo_path):
#                 from reportlab.platypus import Image as RLImage
#                 logo_cell = RLImage(logo_path, width=60*mm, height=38*mm)
#         except:
#             logo_cell = Paragraph("", normal_style)
        
#         header_info_data = [
#             [logo_cell, ''],
#             ['', Paragraph('BON DE COMMANDE', header_title_style)],
#             ['', Paragraph(f'N° {bon_commande.numero_bc}', header_info_style)],
#             ['', Paragraph(f'Date : {bon_commande.date_generation.strftime("%d/%m/%Y")}', header_info_style)],
#         ]
        
#         header_info_table = Table(header_info_data, colWidths=[70*mm, 99*mm])
#         header_styles = [
#             ('ALIGN', (0, 0), (0, 0), 'LEFT'),
#             ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
#             ('VALIGN', (0, 0), (0, 0), 'MIDDLE'),
#             ('VALIGN', (1, 0), (1, -1), 'MIDDLE'),
#             ('SPAN', (0, 0), (0, -1)),
#             ('BACKGROUND', (1, 1), (1, -1), colors.HexColor(dark_hex)),
#             ('LEFTPADDING', (1, 0), (1, -1), 15),
#             ('RIGHTPADDING', (1, 0), (1, -1), 15),
#             ('TOPPADDING', (1, 1), (1, 1), 10),
#             ('TOPPADDING', (1, 2), (1, -1), 4),
#             ('BOTTOMPADDING', (1, 1), (1, -1), 10),
#         ]
#         if filiale_code == 'PRESTIGIM':
            
#             header_styles.extend([
#                 ('BACKGROUND', (0, 0), (0, -1), colors.HexColor(dark_hex)),
#                 ('BOX', (0, 0), (0, -1), 0.8, colors.HexColor(dark_hex)),
#                 ('LINEAFTER', (0, 0), (0, -1), 6, colors.white)
#             ])
#         header_info_table.setStyle(TableStyle(header_styles))
#         story.append(header_info_table)
#         story.append(Spacer(1, 8*mm))
        
#         # ========== ACHETEUR & FOURNISSEUR ==========
#         acheteur_text = brand.get('acheteur_text', f'''<b>LD HOLDINGS</b><br/>Abidjan, Côte d'Ivoire<br/>Email : holding@ld-holdings.com<br/>Tél : +225 27 22 25 48 10''')
        
#         fournisseur_text = f'''<b>{fournisseur.nom_fournisseur}</b><br/>{fournisseur.adresse or ""}<br/>Tél : {fournisseur.contact}<br/>Email : {fournisseur.mail}'''
        
#         parties_data = [
#             [Paragraph('ACHETEUR', section_style), Paragraph('FOURNISSEUR', section_style)],
#             [Paragraph(acheteur_text, small_style), Paragraph(fournisseur_text, small_style)]
#         ]
        
#         parties_table = Table(parties_data, colWidths=[85*mm, 85*mm])
#         parties_table.setStyle(TableStyle([
#             ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(primary_hex)),
#             ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#             ('BACKGROUND', (0, 1), (-1, 1), colors.white),
#             ('BOX', (0, 0), (-1, -1), 1.5, colors.HexColor(primary_hex)),
#             ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor(primary_hex)),
#             ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e0e0e0")),
#             ('PADDING', (0, 0), (-1, -1), 8),
#             ('TOPPADDING', (0, 0), (-1, 0), 5),
#             ('BOTTOMPADDING', (0, 0), (-1, 0), 5),
#             ('VALIGN', (0, 0), (-1, -1), 'TOP'),
#             ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
#         ]))
#         story.append(parties_table)
#         story.append(Spacer(1, 5*mm))
        
#        # ========== DÉTAILS COMMANDE ==========
#        # urgence_display = dict(demande._meta.get_field('urgence').choices).get(demande.urgence, demande.urgence)
#        # type_achat_display = dict(demande._meta.get_field('type_achat').choices).get(demande.type_achat, demande.type_achat)
#        # date_besoin_str = demande.date_besoin.strftime("%d/%m/%Y") if demande.date_besoin else "—"
        
#         details_label_style = ParagraphStyle(
#             'DetailsLabel',
#             parent=styles['Normal'],
#             fontSize=9,
#             leading=11,
#             textColor=colors.HexColor("#2c3e50"),
#             fontName='Helvetica-Bold'
#         )
        
#         details_value_style = ParagraphStyle(
#             'DetailsValue',
#             parent=styles['Normal'],
#             fontSize=9,
#             leading=11,
#             textColor=colors.HexColor("#2c3e50")
#         )
        
        
#         # ========== TABLEAU ARTICLES ==========
#         articles_header_style = ParagraphStyle(
#             'ArticlesHeader',
#             parent=styles['Normal'],
#             fontSize=10,
#             textColor=colors.white,
#             fontName='Helvetica-Bold',
#             alignment=1
#         )
        
#         articles_data_style = ParagraphStyle(
#             'ArticlesData',
#             parent=styles['Normal'],
#             fontSize=9,
#             leading=11,
#             textColor=colors.HexColor("#2c3e50"),
#             alignment=1
#         )
        
#         articles_data_left_style = ParagraphStyle(
#             'ArticlesDataLeft',
#             parent=styles['Normal'],
#             fontSize=9,
#             leading=11,
#             textColor=colors.HexColor("#2c3e50"),
#             alignment=0
#         )
        
#         articles_data = [[
#             Paragraph('ARTICLE', articles_header_style),
#             Paragraph('QTÉ', articles_header_style),
#             Paragraph('PRIX UNITAIRE<br/>(FCFA)', articles_header_style),
#             Paragraph('MONTANT<br/>(FCFA)', articles_header_style)
#         ]]

#         if articles_bc:
#             for article in articles_bc:
#                 articles_data.append([
#                     Paragraph(article.nom_article or "—", articles_data_left_style),
#                     Paragraph(str(article.quantite or "—"), articles_data_style),
#                     Paragraph(f"{article.prix_unitaire:,.0f}" if article.prix_unitaire else "—", articles_data_style),
#                     Paragraph(f"{article.montant_total():,.0f}", articles_data_style)
#                 ])
#         else:
#             # Fallback historique si un ancien BC n'a pas de liaison articles.
#             articles_data.append([
#                 Paragraph(demande.designation or "—", articles_data_left_style),
#                 Paragraph(str(demande.quantite or "—"), articles_data_style),
#                 Paragraph(f"{demande.prix_unitaire:,.0f}" if demande.prix_unitaire else "—", articles_data_style),
#                 Paragraph(f"{bon_commande.montant_total:,.0f}", articles_data_style)
#             ])
        
#         articles_table = Table(articles_data, colWidths=[70*mm, 25*mm, 37.5*mm, 37.5*mm])
#         articles_table.setStyle(TableStyle([
#             ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(primary_hex)),
#             ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#             ('BACKGROUND', (0, 1), (-1, -1), colors.white),
#             ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor("#2c3e50")),
#             ('BOX', (0, 0), (-1, -1), 1.5, colors.HexColor(primary_hex)),
#             ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor(primary_hex)),
#             ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e0e0e0")),
#             ('ALIGN', (0, 0), (0, 0), 'CENTER'),
#             ('ALIGN', (1, 0), (-1, 0), 'CENTER'),
#             ('ALIGN', (0, 1), (0, -1), 'LEFT'),
#             ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
#             ('PADDING', (0, 0), (-1, -1), 6),
#             ('TOPPADDING', (0, 0), (-1, 0), 6),
#             ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
#             ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
#         ]))
#         story.append(articles_table)
#         story.append(Spacer(1, 5*mm))
        
#         # ========== TOTAUX ==========
#         sous_total = bon_commande.sous_total or bon_commande.montant_total
#         tva = bon_commande.tva or 0
#         total_ttc = (bon_commande.montant_total or 0) + (tva or 0)
        
#         totaux_label_style = ParagraphStyle(
#             'TotauxLabel',
#             parent=styles['Normal'],
#             fontSize=10,
#             fontName='Helvetica-Bold',
#             alignment=2,
#             textColor=colors.HexColor("#2c3e50")
#         )
        
#         totaux_value_style = ParagraphStyle(
#             'TotauxValue',
#             parent=styles['Normal'],
#             fontSize=10,
#             fontName='Helvetica-Bold',
#             alignment=2,
#             textColor=colors.HexColor("#2c3e50")
#         )
        
#         totaux_final_label_style = ParagraphStyle(
#             'TotauxFinalLabel',
#             parent=styles['Normal'],
#             fontSize=11,
#             fontName='Helvetica-Bold',
#             alignment=2,
#             textColor=colors.white
#         )
        
#         totaux_final_value_style = ParagraphStyle(
#             'TotauxFinalValue',
#             parent=styles['Normal'],
#             fontSize=11,
#             fontName='Helvetica-Bold',
#             alignment=2,
#             textColor=colors.white
#         )
        
#         totaux_data = [
#             [Paragraph('Sous-total HT', totaux_label_style), Paragraph(f'{sous_total:,.0f} FCFA', totaux_value_style)],
#             [Paragraph('TVA', totaux_label_style), Paragraph(f'{tva:,.0f} FCFA', totaux_value_style)],
#             [Paragraph('TOTAL TTC', totaux_final_label_style), Paragraph(f'{total_ttc:,.0f} FCFA', totaux_final_value_style)],
#         ]
#         totaux_table = Table(totaux_data, colWidths=[115*mm, 55*mm])
#         totaux_table.setStyle(TableStyle([
#             ('BACKGROUND', (0, 0), (-1, 1), colors.white),
#             ('BACKGROUND', (0, 2), (-1, 2), colors.HexColor(primary_hex)),
#             ('BOX', (0, 0), (-1, -1), 1.5, colors.HexColor(primary_hex)),
#             ('LINEBELOW', (0, 1), (-1, 1), 1.5, colors.HexColor(primary_hex)),
#             ('INNERGRID', (0, 0), (-1, 1), 0.5, colors.HexColor("#e0e0e0")),
#             ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
#             ('PADDING', (0, 0), (-1, -1), 6),
#             ('TOPPADDING', (0, 2), (-1, 2), 8),
#             ('BOTTOMPADDING', (0, 2), (-1, 2), 8),
#             ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
#         ]))
#         story.append(totaux_table)
#         story.append(Spacer(1, 5*mm))
        
#         # ========== CONDITIONS ==========
#         conditions_label_style = ParagraphStyle(
#             'ConditionsLabel',
#             parent=styles['Normal'],
#             fontSize=9,
#             leading=11,
#             textColor=colors.HexColor("#2c3e50"),
#             fontName='Helvetica-Bold'
#         )
        
#         conditions_value_style = ParagraphStyle(
#             'ConditionsValue',
#             parent=styles['Normal'],
#             fontSize=9,
#             leading=11,
#             textColor=colors.HexColor("#2c3e50")
#         )
        
#         conditions_data = [
#             [Paragraph('Conditions Paiement', conditions_label_style), Paragraph(bon_commande.conditions_paiement or "—", conditions_value_style)],
#             [Paragraph('Délai Livraison', conditions_label_style), Paragraph(bon_commande.delai_livraison or "—", conditions_value_style)],
#             [Paragraph('Adresse Livraison', conditions_label_style), Paragraph(bon_commande.adresse_livraison or "—", conditions_value_style)],
#             [Paragraph('Moyen Paiement', conditions_label_style), Paragraph(bon_commande.moyen_paiement or "—", conditions_value_style)],
#         ]
        
#         conditions_table = Table(conditions_data, colWidths=[48*mm, 122*mm])
#         conditions_table.setStyle(TableStyle([
#             ('BACKGROUND', (0, 0), (-1, -1), colors.white),
#             ('BOX', (0, 0), (-1, -1), 1.5, colors.HexColor(primary_hex)),
#             ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e0e0e0")),
#             ('PADDING', (0, 0), (-1, -1), 6),
#             ('ALIGN', (0, 0), (0, -1), 'LEFT'),
#             ('ALIGN', (1, 0), (1, -1), 'LEFT'),
#             ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
#         ]))
#         story.append(conditions_table)
#         story.append(Spacer(1, 8*mm))
        
#         # ========== SIGNATURES ==========
#         sig_title_style = ParagraphStyle(
#             'SigTitle',
#             parent=styles['Normal'],
#             fontSize=10,
#             fontName='Helvetica-Bold',
#             alignment=1,
#             textColor=colors.HexColor(primary_hex)
#         )
        
#         sig_line_style = ParagraphStyle(
#             'SigLine',
#             parent=styles['Normal'],
#             fontSize=9,
#             alignment=1,
#             textColor=colors.HexColor("#2c3e50")
#         )
        
#         signatures_data = [
#             [Paragraph('SIGNATURE ACHETEUR', sig_title_style), Paragraph('', sig_line_style), Paragraph('SIGNATURE FOURNISSEUR', sig_title_style)],
#             [Paragraph('', sig_line_style), Paragraph('', sig_line_style), Paragraph('', sig_line_style)],
#             [Paragraph('', sig_line_style), Paragraph('', sig_line_style), Paragraph('', sig_line_style)],
#             [Paragraph('Date : _______________', sig_line_style), Paragraph('', sig_line_style), Paragraph('Date : _______________', sig_line_style)],
#         ]
        
#         signatures_table = Table(signatures_data, colWidths=[60*mm, 25*mm, 60*mm], rowHeights=[8*mm, 10*mm, 3*mm, 6*mm])
#         signatures_table.setStyle(TableStyle([
#             ('ALIGN', (0, 0), (0, -1), 'CENTER'),
#             ('ALIGN', (2, 0), (2, -1), 'CENTER'),
#             ('VALIGN', (0, 0), (-1, -1), 'TOP'),
#             ('LINEABOVE', (0, 2), (0, 2), 1, colors.HexColor(primary_hex)),
#             ('LINEABOVE', (2, 2), (2, 2), 1, colors.HexColor(primary_hex)),
#         ]))
#         story.append(signatures_table)
        
#         # ========== FOOTER ==========
#         footer_style = ParagraphStyle(
#             'Footer',
#             parent=styles['Normal'],
#             fontSize=8,
#             alignment=1,
#             textColor=colors.HexColor("#7f8c8d"),
#             fontName='Helvetica-Oblique'
#         )
#         story.append(Spacer(1, 3*mm))
#         footer_text = 'Ce bon de commande est valable 30 jours à compter de sa date d\'émission. Toute modification doit être communiquée par écrit.'
#         story.append(Paragraph(footer_text, footer_style))
        
#         doc.build(story)
        
#         pdf = buffer.getvalue()
#         buffer.close()

#         response = HttpResponse(pdf, content_type='application/pdf')
#         response['Content-Disposition'] = f'attachment; filename="BC_{bon_commande.numero_bc}.pdf"'
#         return response
    
#------------------------------------------------  
class TelechargerBCView(View):
  
    def get(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        if user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')

        bon_commande = get_object_or_404(BonCommande, id=pk)
        demande      = bon_commande.demande
        fournisseur  = bon_commande.fournisseur
        articles_bc  = list(bon_commande.articles.all().order_by('id'))

        buffer = BytesIO()
        pdf    = self._build_pdf(buffer, bon_commande, demande, fournisseur, articles_bc, user)
        buffer.seek(0)

        response = HttpResponse(buffer.read(), content_type='application/pdf')
        response['Content-Disposition'] = (
            f'attachment; filename="BC_{bon_commande.numero_bc}.pdf"'
        )
        return response

    BRANDING = {
        'GROUP-LD-HOLDINGS': {
            'primary'        : '#004346',
            'logo'           : 'Logo-LD-Holdings-White-background-1.png',
            'logo_w'         : 45*mm,
            'logo_h'         : 45*mm,
            'header_layout'  : 'centered_logo_only',  
            'company_info'   : (
                'LD HOLDINGS SAS au Capital de 50 Millions de Francs CFA\n'
                'RCCM N° CI-ABJ-03-2025-B16-00128 – NCC : 2506834 X\n'
                'Cocody 2 Plateaux 8ème Tranche - 1506 Rue Pierre Fakhoury\n'
                '28 BPM 1454 Abidjan 28 – Téléphone : +225 27 22 59 27 04\n'
                'holding@Ld-holdings.com – www.Ld-holdings.com'
            ),
            'contact_do'     : '+225 27 22 59 27 04',
            'footer_type'    : 'text_only',
            'footer_text'    : (
                'LD HOLDINGS SAS au Capital de 50 Millions de Francs CFA\n'
                'RCCM N° CI-ABJ-03-2025-B16-00128 – NCC : 2506834 X\n'
                'Cocody 2 Plateaux 8ème Tranche - 1506 Rue Pierre Fakhoury\n'
                '28 BPM 1454 Abidjan 28 – Téléphone : +225 27 22 59 27 04\n'
                'holding@Ld-holdings.com – www.Ld-holdings.com'
            ),
            'footer_color'   : None,
        },
        'ENICAL': {
            'primary'        : "#0C0101",
            'logo'           : 'cropped-logo-nobackground-1000.png',
            'logo_w'         : 48*mm,
            'logo_h'         : 20*mm,
            'header_layout'  : 'left_logo_right_info',
            'company_info'   : (
                'Enical SAS au Capital de 30 millions de Francs CFA\n'
                'RCCM N° CI-ABJ-2023-M-30353 – CC N° 1619270 Z\n'
                'Plateau Tour SAMA 10ème étage – 28 BPM 1454 Abidjan 28\n'
                'Tél : +225 27 22 25 48 10 / +225 07 87 30 64 19\n'
                'business@enical-ci.com – www.enical-ci.com\n'
                'Compte Bancaire GTBANK N° CI163 01202 000000307130 73'
            ),
            'contact_do'     : '+225 27 22 25 48 10',
            'footer_type'    : 'services_right_bar',
            'footer_bar_color': '#A60A0D',
            'footer_services': [
                'Business Intelligence & Data Visualisation',
                'Réseaux & Sécurité Informatique',
                'Contrôle d\'accès & Gestion de temps de présence',
                'Développement d\'applications',
                'Intégration de solutions',
                'Audit, Conseil & formation dans le Digital',
            ],
            'footer_cols'    : 1,
            'footer_color'   : '#A60A0D',
        },
        'NEXTSKILLS': {
           
            'primary'        : '#5C368D',
            'logo'           : 'next-skills.png',
            'logo_w'         : 48*mm,
            'logo_h'         : 22*mm,
        
            'header_layout'  : 'nextskills',
            
            'company_info'   : '',
            'contact_do'     : '+225 27 22 25 48 10',
           
            'footer_type'    : 'nextskills_band',
            'footer_band_color' : '#7A9A5B',   # vert olive
            'footer_square_color': '#2B7FB9',  # carré bleu
            'footer_text'    : (
                'NEXT SKILLS SARL au Capital de 25 Millions de Francs CFA. '
                'RCCM N° CI-ABJ-03-2025-B12-05788 – NCC : 2506982 Z\n'
                '28 BP 1454 Abidjan 28 – Tél : +225 27 22 25 48 10. '
                'compétence@nextskills.com – www.nextskills.com\n'
                'Abidjan-Plateau – Avenue Lamblin – Immeuble Tour SAMA – 10ème étage'
            ),
            'footer_color'   : '#7A9A5B',
        },
        'TELIGENX': {
            'primary'        : '#86A5BC',
            'logo'           : 'logo2Teligenx.png',
            'logo_w'         : 48*mm,
            'logo_h'         : 18*mm,
            'header_layout'  : 'left_logo_right_info',
            'company_info'   : (
                'Teligenx SAS au Capital de 25 Millions de Francs CFA\n'
                'RCCM N° CI-ABJ-2020-B-08842 – CC N° 2026773 X\n'
                'Plateau – Avenue Lamblin – Tour SAMA – 10ème étage\n'
                '28 BP 1454 Abidjan 28 – Tél : +225 27 22 25 48 10\n'
                'info@teligenx.com – www.teligenx.com'
            ),
            'contact_do'     : '+225 27 22 25 48 10',
            'footer_type'    : 'services_right_bar',
            'footer_bar_color': '#86A5BC',
            'footer_services': [
                'ETUDES – CONSEIL – FORMATION\n• Intelligence économique\n• Gouvernance de données\n• Stratégie & Management',
                'FACILITATION D\'AFFAIRES\n• Facilities Management\n• Intermédiation d\'affaires\n• Représentation commerciale',
            ],
            'footer_cols'    : 2,
            'footer_color'   : '#2B6CB0',
        },
        'PRESTIGIM': {
            'primary'        : '#8293A4',
            'logo'           : 'Logo-Prestigim.png',
            'logo_w'         : 48*mm,
            'logo_h'         : 22*mm,
            'header_layout'  : 'centered',
            'company_info'   : (
                'PRESTIGIM SAS\n'
                'Cocody 2 Plateaux 8ème Tranche\n'
                '28 BPM 1454 Abidjan 28\n'
                'info@siniproperty.com\n'
                'Tél : +225 27 22 50 38 01'
            ),
            'contact_do'     : '+225 27 22 50 38 01',
            'footer_type'    : 'text_only',
            'footer_text'    : (
                'PRESTIGIM SAS – Cocody 2 Plateaux 8ème Tranche – 28 BPM 1454 Abidjan 28\n'
                'info@siniproperty.com – Tél : +225 27 22 50 38 01'
            ),
            'footer_color'   : None,
        },
        'FAGARAPARTNERS': {
            'primary'        : '#0E1B29',
            'logo'           : 'Logo-Fagara-aArtners-Original-Transparent-copie.png',
            'logo_w'         : 48*mm,
            'logo_h'         : 22*mm,
            'header_layout'  : 'centered',
            'company_info'   : (
                'FAGARA PARTNERS\n'
                'Abidjan, Côte d\'Ivoire\n'
                'partners@fagarapartners.com\n'
                'Tél : +971 50 561 6990'
            ),
            'contact_do'     : '+971 50 561 6990',
            'footer_type'    : 'text_only',
            'footer_text'    : (
                'FAGARA PARTNERS – Abidjan, Côte d\'Ivoire\n'
                'partners@fagarapartners.com – Tél : +971 50 561 6990'
            ),
            'footer_color'   : None,
        },
        'SINIPROPERTY': {
            'primary'        : '#707070',
            'logo'           : 'siniproperty.png',
            'logo_w'         : 40*mm,
            'logo_h'         : 25*mm,
            'header_layout'  : 'centered_logo_only',
            'company_info'   : '',
            'contact_do'     : '+225 27 22 50 38 02',
            'footer_type'    : 'text_only',
            'footer_text'    : (
                'SINI PROPERTY SAS au Capital de 30 Millions de Francs CFA\n'
                'RCCM N° CI-ABJ-2020-M-06112 – CC N° 1538214 U\n'
                'Agrément Agent immobilier numéro 025 /MHLS/DGLCV/DL/SDH/KFT\n'
                'Cocody 2 Plateaux 8ème Tranche Rue L 130 – 28 BP 1454 Abidjan 28\n'
                'Tél : +225 27 22 50 38 02 – Fax : +225 27 22 50 38 03\n'
                'info@siniproperty.com – www.siniproperty.com'
            ),
            'footer_color'   :'#707070',
        },
    }

    @staticmethod
    def _montant_en_lettres(montant):
       
        try:
            n = int(montant)
        except (TypeError, ValueError):
            return "Zéro franc CFA"

        unites   = ['', 'un', 'deux', 'trois', 'quatre', 'cinq', 'six', 'sept',
                    'huit', 'neuf', 'dix', 'onze', 'douze', 'treize', 'quatorze',
                    'quinze', 'seize', 'dix-sept', 'dix-huit', 'dix-neuf']
        dizaines = ['', '', 'vingt', 'trente', 'quarante', 'cinquante',
                    'soixante', 'soixante', 'quatre-vingt', 'quatre-vingt']

        def centaines(n):
            if n == 0:
                return ''
            if n < 20:
                return unites[n]
            d, u = divmod(n, 10)
            if d == 7:
                return dizaines[d] + ('-' if u else '') + (unites[10 + u] if u else 'dix')
            if d == 9:
                return 'quatre-vingt' + ('-' if u else 's' if not u else '') + (unites[u] if u else '')
            return dizaines[d] + ('-et-' if u == 1 and d in (2,3,4,5,6) else '-' if u else '') + unites[u]

        def groupe(n):
            c, r = divmod(n, 100)
            txt = ''
            if c == 1:
                txt += 'cent '
            elif c > 1:
                txt += unites[c] + ' cent' + ('s ' if r == 0 else ' ')
            txt += centaines(r)
            return txt.strip()

        if n == 0:
            return 'Zéro franc CFA'

        milliards, r = divmod(n, 1_000_000_000)
        millions,  r = divmod(r, 1_000_000)
        milliers,  r = divmod(r, 1_000)

        parts = []
        if milliards:
            parts.append(groupe(milliards) + ' milliard' + ('s' if milliards > 1 else ''))
        if millions:
            parts.append(groupe(millions) + ' million' + ('s' if millions > 1 else ''))
        if milliers == 1:
            parts.append('mille')
        elif milliers > 1:
            parts.append(groupe(milliers) + ' mille')
        if r:
            parts.append(groupe(r))

        result = ' '.join(parts).strip()
        result = result[0].upper() + result[1:] if result else 'Zéro'
        return result + ' franc' + ('s' if n > 1 else '') + ' CFA HT'


    def _build_pdf(self, buffer, bon_commande, demande, fournisseur, articles_bc, do_user):
       
        if bon_commande.acheteur_endossataire == 'GROUP':
            brand_key = 'GROUP-LD-HOLDINGS'
        else:
            
            filiale = demande.user.filiale
            brand_key = filiale
        
        brand   = self.BRANDING.get(brand_key, self.BRANDING['GROUP-LD-HOLDINGS'])
        primary = colors.HexColor(brand['primary'])

        img_dir = os.path.join(settings.BASE_DIR, 'AchatProcess', 'static', 'img')

        doc = SimpleDocTemplate(
            buffer, pagesize=A4,
            rightMargin=10*mm, leftMargin=10*mm,
            topMargin=8*mm,   bottomMargin=18*mm,
        )

        styles   = getSampleStyleSheet()
        story    = []

       
        def _style(name, **kw):
            return ParagraphStyle(name, parent=styles['Normal'], **kw)

        normal      = _style('N',  fontSize=8,  leading=10, textColor=colors.HexColor('#2c3e50'))
        normal_bold = _style('NB', fontSize=8,  leading=10, textColor=colors.HexColor('#2c3e50'), fontName='Helvetica-Bold')
        small       = _style('S',  fontSize=7,  leading=9, textColor=colors.HexColor('#2c3e50'))
        small_bold  = _style('SB', fontSize=7,  leading=9, textColor=colors.HexColor('#2c3e50'), fontName='Helvetica-Bold')
        white_bold  = _style('WB', fontSize=9,  leading=12, textColor=colors.white, fontName='Helvetica-Bold')
        white_small = _style('WS', fontSize=8,  leading=10, textColor=colors.white)
        center_bold = _style('CB', fontSize=9,  leading=12, textColor=colors.HexColor('#2c3e50'),
                             fontName='Helvetica-Bold', alignment=1)
        right_small = _style('RS', fontSize=8,  leading=10, textColor=colors.HexColor('#555555'), alignment=2)
        info_style  = _style('INFO', fontSize=8, leading=11, textColor=colors.HexColor('#333333'))

        PAGE_W = 180*mm  

        
        def _load_logo():
            logo_path = os.path.join(img_dir, brand['logo'])
            if not os.path.exists(logo_path):
                logo_path = os.path.join(img_dir, 'Logo-LD-Holdings-White-background-1.png')
            if os.path.exists(logo_path):
                return RLImage(logo_path, width=brand['logo_w'], height=brand['logo_h'])
            return Paragraph('', normal)

        layout = brand['header_layout']

        if layout == 'centered_logo_only':
           
            logo_cell = _load_logo()
            header_table = Table(
                [[logo_cell]],
                colWidths=[PAGE_W],
            )
            header_table.setStyle(TableStyle([
                ('ALIGN',  (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING',    (0, 0), (-1, -1), 1),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
            ]))

        elif layout == 'centered':
            
            logo_cell  = _load_logo()
            info_lines = brand['company_info'].split('\n') if brand['company_info'] else []
            info_paras = [Paragraph(l, _style('CI', fontSize=7, leading=9,
                          textColor=colors.HexColor('#555555'), alignment=1))
                          for l in info_lines]
            header_table = Table(
                [[logo_cell], *[[p] for p in info_paras]],
                colWidths=[PAGE_W],
            )
            header_table.setStyle(TableStyle([
                ('ALIGN',  (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING',    (0, 0), (-1, -1), 1),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
            ]))

        elif layout == 'nextskills':
            
            logo_cell = _load_logo()
            header_table = Table(
                [[logo_cell, '']],
                colWidths=[65*mm, PAGE_W - 65*mm],
            )
            header_table.setStyle(TableStyle([
                ('ALIGN',  (0, 0), (0, 0), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING',    (0, 0), (-1, -1), 2),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
            ]))

        else:
            
            logo_cell  = _load_logo()
            info_lines = brand['company_info'].split('\n') if brand['company_info'] else []
            info_block = Paragraph(
                '<br/>'.join(info_lines),
                _style('CI2', fontSize=7, leading=10, textColor=colors.HexColor('#333333'), alignment=0)
            )
           
            col_logo  = 60*mm          
            col_space = 30*mm     
            col_info  = PAGE_W - col_logo - col_space 
            header_table = Table(
                [[logo_cell, '', info_block]],
                colWidths=[col_logo, col_space, col_info],
            )
            header_table.setStyle(TableStyle([
                ('ALIGN',  (0, 0), (0, 0), 'LEFT'),
                ('ALIGN',  (2, 0), (2, 0), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('TOPPADDING',    (0, 0), (-1, -1), 2),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                ('LEFTPADDING',   (0, 0), (-1, -1), 0),
                ('RIGHTPADDING',  (0, 0), (-1, -1), 0),
            ]))

        story.append(header_table)
        story.append(Spacer(1, 12*mm))

       
        titre_style = _style(
            'TITRE', fontSize=12, leading=16,
            textColor=colors.HexColor('#1a1a1a'),
            fontName='Helvetica-Bold', alignment=0,
            underlineProportion=0.05,
        )
        bc_num   = bon_commande.numero_bc
        bc_date  = bon_commande.date_generation.strftime('%d/%m/%Y')
        titre_para = Paragraph(f'<u>BON DE COMMANDE N° {bc_num}</u>', titre_style)
       
        titre_table = Table([[titre_para]], colWidths=[PAGE_W])
        titre_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ]))
        story.append(titre_table)
        story.append(Spacer(1, 6*mm))

       

        designation  = demande.designation if hasattr(demande, 'designation') and demande.designation else (
                        demande.description if hasattr(demande, 'description') else '—')

        do_name      = f"{do_user.prenom} {do_user.nom}" if (do_user.prenom and do_user.nom) else do_user.email
        do_contact   = brand.get('contact_do', '')
        ref_doc      = f"Demande N° {demande.id} du {demande.date_soumission.strftime('%d/%m/%Y')}"

        fourn_text   = (
            f"<b>{fournisseur.nom_fournisseur}</b><br/>"
            f"{fournisseur.adresse or ''}<br/>"
            f"Tél : {fournisseur.contact or '—'}<br/>"
            f"Email : {fournisseur.mail or '—'}"
        )
        cond_comm    = getattr(bon_commande, 'conditions_commerciales', '—') or '—'

        def _lbl(txt):
            return Paragraph(f'<b>{txt}</b>', small_bold)

        def _val(txt):
            return Paragraph(txt, small)

        def _val_html(txt):
            return Paragraph(txt, _style('VH', fontSize=8, leading=10, textColor=colors.HexColor('#2c3e50')))

        col_l = 90*mm
        col_r = PAGE_W - col_l

        info_data = [
            # Ligne en-têtes colorées
            [
                Paragraph('Nature de prestation', white_bold),
                Paragraph('Référence du document', white_bold),
            ],
            [
                _val(designation),
                _val_html(
                    f'<b>Réf :</b> {ref_doc}<br/>'
                    f'<b>Suivi par :</b> {do_name}<br/>'
                    f'<b>Tél :</b> {do_contact}'
                ),
            ],
            [
                Paragraph('Fournisseur', white_bold),
                Paragraph('Conditions Commerciales', white_bold),
            ],
            [
                _val_html(fourn_text),
                _val(cond_comm),
            ],
        ]

        info_table = Table(info_data, colWidths=[col_l, col_r])
        info_table.setStyle(TableStyle([
            # Fond des en-têtes (lignes 0 et 2)
            ('BACKGROUND',    (0, 0), (-1, 0), primary),
            ('BACKGROUND',    (0, 2), (-1, 2), primary),
            # Fond des données
            ('BACKGROUND',    (0, 1), (-1, 1), colors.white),
            ('BACKGROUND',    (0, 3), (-1, 3), colors.white),
            # Bordures
            ('BOX',           (0, 0), (-1, -1), 1, primary),
            ('INNERGRID',     (0, 0), (-1, -1), 0.4, colors.HexColor('#d0d0d0')),
            # Padding
            ('PADDING',       (0, 0), (-1, -1), 4),
            ('TOPPADDING',    (0, 0), (-1, 0), 3),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 3),
            ('TOPPADDING',    (0, 2), (-1, 2), 3),
            ('BOTTOMPADDING', (0, 2), (-1, 2), 3),
            ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(info_table)
        story.append(Spacer(1, 5*mm))

        
        #  TABLEAU 2 : Articles
       
        art_hdr = _style('AH', fontSize=9, leading=11, textColor=colors.white,
                         fontName='Helvetica-Bold', alignment=1)
        art_ctr = _style('AC', fontSize=8, leading=11, textColor=colors.HexColor('#2c3e50'), alignment=1)
        art_lft = _style('AL', fontSize=8, leading=11, textColor=colors.HexColor('#2c3e50'), alignment=0)

        art_data = [[
            Paragraph('ARTICLE',            art_hdr),
            Paragraph('QTÉ',                art_hdr),
            Paragraph('PRIX UNITAIRE\n(FCFA)', art_hdr),
            Paragraph('MONTANT HT\n(FCFA)',    art_hdr),
        ]]

        montant_ht = Decimal('0')
        if articles_bc:
            for art in articles_bc:
                mt = art.montant_total()
                montant_ht += mt
                art_data.append([
                    Paragraph(art.nom_article or '—', art_lft),
                    Paragraph(str(art.quantite or '—'), art_ctr),
                    Paragraph(f"{art.prix_unitaire:,.0f}" if art.prix_unitaire else '—', art_ctr),
                    Paragraph(f"{mt:,.0f}", art_ctr),
                ])
        else:
            montant_ht = bon_commande.montant_total or Decimal('0')
            art_data.append([
                Paragraph(designation, art_lft),
                Paragraph('—', art_ctr),
                Paragraph('—', art_ctr),
                Paragraph(f"{montant_ht:,.0f}", art_ctr),
            ])

        # Ligne MONTANT TOTAL HT
        total_label = _style('TL', fontSize=9, leading=11, textColor=colors.HexColor('#2c3e50'),
                             fontName='Helvetica-Bold', alignment=2)
        total_val   = _style('TV', fontSize=9, leading=11, textColor=colors.HexColor('#2c3e50'),
                             fontName='Helvetica-Bold', alignment=1)
        art_data.append([
            Paragraph('', art_lft),
            Paragraph('', art_ctr),
            Paragraph('MONTANT TOTAL HT', total_label),
            Paragraph(f"{montant_ht:,.0f}", total_val),
        ])

        art_table = Table(art_data, colWidths=[85*mm, 22*mm, 40*mm, 33*mm])
        n_rows = len(art_data)
        art_table.setStyle(TableStyle([
            # En-tête colorée (ligne 0)
            ('BACKGROUND',    (0, 0), (-1, 0), primary),
            # Corps blanc
            ('BACKGROUND',    (0, 1), (-1, n_rows - 2), colors.white),
            # Ligne total : fond léger
            ('BACKGROUND',    (0, n_rows - 1), (-1, n_rows - 1), colors.HexColor('#f0f0f0')),
            # Bordures
            ('BOX',           (0, 0), (-1, n_rows - 2), 1, primary),
            ('INNERGRID',     (0, 0), (-1, n_rows - 2), 0.4, colors.HexColor('#d0d0d0')),
            ('BOX',           (0, n_rows - 1), (-1, n_rows - 1), 1, primary),
            # Padding
            ('PADDING',       (0, 0), (-1, -1), 3),
            ('TOPPADDING',    (0, 0), (-1, 0), 3),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 3),
            ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
            # Fusion des 2 premières colonnes sur la ligne total
            ('SPAN',          (0, n_rows - 1), (1, n_rows - 1)),
        ]))
        story.append(art_table)
        story.append(Spacer(1, 4*mm))

        sous_total = bon_commande.sous_total if bon_commande.sous_total is not None else montant_ht
        tva        = bon_commande.tva or Decimal('0')
        total_ttc  = sous_total + tva

        summary_data = [
            [Paragraph('Sous-total HT', total_label), Paragraph(f'{sous_total:,.0f} FCFA', total_val)],
            [Paragraph('TVA', total_label), Paragraph(f'{tva:,.0f} FCFA', total_val)],
            [Paragraph('TOTAL TTC', white_bold), Paragraph(f'{total_ttc:,.0f} FCFA', white_bold)],
        ]
        summary_table = Table(summary_data, colWidths=[130*mm, 50*mm])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 1), (-1, 1), colors.white),
            ('BACKGROUND', (0, 2), (-1, 2), primary),
            ('TEXTCOLOR', (0, 2), (-1, 2), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOX', (0, 0), (-1, -1), 1, primary),
            ('INNERGRID', (0, 0), (-1, -2), 0.4, colors.HexColor('#d0d0d0')),
            ('PADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 4*mm))

        lettres    = self._montant_en_lettres(total_ttc)

        lettres_style = _style('LS', fontSize=8, leading=11,
                               textColor=colors.HexColor('#1a1a1a'), fontName='Helvetica-Oblique')
        story.append(Paragraph(
            f'<i>Arrêté le présent bon à la somme de <b>{lettres}</b>.</i>',
            lettres_style
        ))
        story.append(Spacer(1, 2*mm))

        # Supprimer le tableau des Conditions Commerciales (déjà dans le premier tableau)


      
        MOIS_FR = {
            1: 'janvier', 2: 'février', 3: 'mars', 4: 'avril',
            5: 'mai', 6: 'juin', 7: 'juillet', 8: 'août',
            9: 'septembre', 10: 'octobre', 11: 'novembre', 12: 'décembre'
        }
        today = bon_commande.date_generation
        date_fr = f"Abidjan, {today.day} {MOIS_FR[today.month]} {today.year}"

        # Nom et titre du DO
        do_full_name = (
            f"{do_user.prenom} {do_user.nom}".strip()
            if (getattr(do_user, 'prenom', '') and getattr(do_user, 'nom', ''))
            else do_user.email
        )
        do_titre = "Directeur des Opérations et Synergies"

        sig_title = _style('ST', fontSize=9, fontName='Helvetica-Bold',
                           alignment=1, textColor=primary)
        sig_sub   = _style('SS', fontSize=8, alignment=1, textColor=colors.HexColor('#555555'))
        sig_name  = _style('SN', fontSize=8, fontName='Helvetica-Bold',
                           alignment=1, textColor=colors.HexColor('#2c3e50'))
        sig_role  = _style('SR', fontSize=7, fontName='Helvetica-Oblique',
                           alignment=1, textColor=colors.HexColor('#555555'))
        sig_date  = _style('SD', fontSize=8, alignment=1, textColor=colors.HexColor('#2c3e50'))

        sig_data = [
           
            [
                Paragraph('SIGNATURE ACHETEUR', sig_title),
                Paragraph('', sig_sub),
                Paragraph('SIGNATURE FOURNISSEUR', sig_title),
            ],
          
            [
                Paragraph(date_fr, sig_date),
                Paragraph('', sig_sub),
                Paragraph('', sig_sub),
            ],
            # Ligne 2 : espace pour cachet/signature (ligne de signature dessinée via style)
            [
                Paragraph('', sig_sub),
                Paragraph('', sig_sub),
                Paragraph('', sig_sub),
            ],
            # Ligne 3 : nom DO + titre | vide | date fournisseur
            [
                Paragraph(do_full_name, sig_name),
                Paragraph('', sig_sub),
                Paragraph('Date : _______________', sig_date),
            ],
            # Ligne 4 : titre DO | vide | vide
            [
                Paragraph(do_titre, sig_role),
                Paragraph('', sig_sub),
                Paragraph('', sig_sub),
            ],
        ]

        sig_table = Table(
            sig_data,
            colWidths=[75*mm, 30*mm, 75*mm],
            rowHeights=[7*mm, 6*mm, 14*mm, 6*mm, 5*mm],
        )
        sig_table.setStyle(TableStyle([
            ('ALIGN',      (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN',     (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING',    (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(sig_table)



        footer_type = brand.get('footer_type', 'text_only')

        def _draw_footer(canvas_obj, doc_obj):
            canvas_obj.saveState()
            page_h = A4[1]
            page_w = A4[0]
            margin = 15*mm

            if footer_type == 'text_only':
                footer_txt = brand.get('footer_text', '')
                canvas_obj.setFont('Helvetica', 8)
                canvas_obj.setFillColor(colors.HexColor('#555555'))
                y = 15*mm
                for line in footer_txt.split('\n'):
                    canvas_obj.drawString(margin, y, line)
                    y -= 10

            elif footer_type == 'nextskills_band':
                # ---- Footer NEXTSKILLS ----
                # Bande verte olive pleine largeur
                band_color   = colors.HexColor(brand.get('footer_band_color', '#7A9A5B'))
                square_color = colors.HexColor(brand.get('footer_square_color', '#2B7FB9'))
                band_h   = 28*mm
                square_w = 14*mm

                # Fond vert olive (toute la largeur page)
                canvas_obj.setFillColor(band_color)
                canvas_obj.rect(0, 0, page_w, band_h, fill=1, stroke=0)

                # Carré bleu en haut à droite de la bande
                canvas_obj.setFillColor(square_color)
                canvas_obj.rect(page_w - square_w, band_h - square_w, square_w, square_w, fill=1, stroke=0)

                # Texte blanc centré dans la bande
                footer_txt = brand.get('footer_text', '')
                footer_lines = footer_txt.split('\n')
                canvas_obj.setFillColor(colors.white)
                canvas_obj.setFont('Helvetica-Bold', 8)
                # Centrer verticalement dans la bande
                line_h = 9
                total_h = len(footer_lines) * line_h
                y_start = (band_h + total_h) / 2 - line_h + 1*mm
                for line in footer_lines:
                    canvas_obj.drawCentredString(page_w / 2, y_start, line)
                    y_start -= line_h

                # ---- Carré violet décoratif en haut à gauche de la PAGE (header ornement)
                purple_color = colors.HexColor('#5C368D')
                sq_corner = 12*mm
                canvas_obj.setFillColor(purple_color)
                canvas_obj.rect(0, page_h - sq_corner, sq_corner, sq_corner, fill=1, stroke=0)

            elif footer_type == 'services_right_bar':
                bar_color = colors.HexColor(brand.get('footer_bar_color', brand['primary']))
                services  = brand.get('footer_services', [])
                n_cols    = brand.get('footer_cols', 1)
                bar_w     = 10*mm 
               
                bar_x     = page_w - bar_w
                
                text_left_edge = page_w - bar_w - 68*mm

                canvas_obj.setFillColor(bar_color)
                canvas_obj.rect(bar_x, 0, bar_w, 35*mm, fill=1, stroke=0)

                canvas_obj.setFillColor(colors.HexColor('#333333'))

                if n_cols == 1:
                    canvas_obj.setFont('Helvetica', 8)
                    y = 30*mm
                    for svc in services:
                        txt = f'• {svc}'
                        canvas_obj.drawString(text_left_edge, y, txt)
                        y -= 9
                else:
                    # TELIGENX : 2 colonnes dans le coin bas-droit, juste avant la barre
                    # Chaque colonne fait ~55mm, les 2 ensemble finissent à text_right_edge
                    col_w     = 58*mm
                    two_col_w = col_w * 2
                    col1_x    = text_left_edge
                    col2_x    = text_left_edge + col_w
                    x_starts  = [col1_x, col2_x]
                    for i, bloc in enumerate(services):
                        x_pos = x_starts[i % 2]
                        y     = 30*mm
                        for line in bloc.split('\n'):
                            if line.startswith('•'):
                                canvas_obj.setFont('Helvetica', 7)
                                canvas_obj.setFillColor(colors.HexColor('#555555'))
                            else:
                                canvas_obj.setFont('Helvetica-Bold', 8)
                                canvas_obj.setFillColor(colors.HexColor('#333333'))
                            canvas_obj.drawString(x_pos, y, line)
                            y -= 9

            canvas_obj.restoreState()


        doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
        return buffer
    
    #----------------------------------------------22222222222222-------------------------
   
#---------------------------------------------- 
     
class BonCommandeDetailView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        if user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:list_bc')
        
        bon_commande = get_object_or_404(BonCommande, id=pk)
        context = {
            'bon_commande': bon_commande,
            'articles_bc': bon_commande.articles.all().order_by('id'),
            'user': user
        }
        return render(request, 'bon_commande/detail.html', context)


class BonCommandeListView(View):
   
    
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        if user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        bons_commande = BonCommande.objects.select_related('demande', 'fournisseur').prefetch_related('articles').all().order_by('-date_generation')

        eligible_list = []
        for demande in DemandeAchat.objects.filter(
            statut__in=['VALIDEE_DFCG', 'VALIDEE_PRESIDENT']
        ).order_by('-date_soumission'):
            articles_disponibles = demande.articles.filter(
                statut_article__in=['VALIDEE_DFCG', 'VALIDEE_PRESIDENT']
            ).annotate(nb_bc=Count('bons_commandes')).filter(nb_bc=0).order_by('id')
            count = articles_disponibles.count()
            if count > 0:
                demande.nb_articles_eligibles = count
                demande.montant_articles_eligibles = sum((a.montant_total() for a in articles_disponibles), Decimal('0'))
                eligible_list.append(demande)
        demandes_eligibles = eligible_list
        
        context = {
            'bons_commande': bons_commande,
            'demandes_eligibles': demandes_eligibles,
            'user': user
        }
        return render(request, 'bon_commande/list.html', context)



#--------------------------------------------

#---------------------------------------
# ========== FOURNISSEURS ==========
class CreateFournisseurView(View):
    
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role not in [ 'DO']:
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        form = FournisseurForm()
        return render(request, 'fournisseur/create.html', {'form': form, 'user': user})

    def post(self, request):
        user = check_session(request)
        if not user or user.role not in [ 'DO']:
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        form = FournisseurForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Fournisseur créé avec succès")
            return redirect('achatProcessApp:list_fournisseurs')
        
        return render(request, 'fournisseur/create.html', {'form': form, 'user': user})


class FournisseurListView(View):
  
    
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        if  user.role != 'DO':
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        fournisseurs = Fournisseur.objects.all()
        form = FournisseurSearchForm(request.GET)
        if form.is_valid():
            if form.cleaned_data.get('statut'):
                fournisseurs = fournisseurs.filter(statut=form.cleaned_data['statut'])
            if form.cleaned_data.get('search'):
                fournisseurs = fournisseurs.filter(
                    Q(nom_fournisseur__icontains=form.cleaned_data['search']) |
                    Q(mail__icontains=form.cleaned_data['search']) |
                    Q(contact__icontains=form.cleaned_data['search'])
                )
        
        fournisseurs = fournisseurs.order_by('nom_fournisseur')
        
        context = {
            'fournisseurs': fournisseurs,
            'form': form,
            'user': user
        }
        return render(request, 'fournisseur/list.html', context)


class FournisseurDetailView(View):
    
    
    def get(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        fournisseur = get_object_or_404(Fournisseur, id=pk)
        bons_commande = fournisseur.boncommande_set.all()
        
        context = {
            'fournisseur': fournisseur,
            'bons_commande': bons_commande,
            'user': user
        }
        return render(request, 'fournisseur/detail.html', context)


class EditFournisseurView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role not in ['DO']:
            #messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        fournisseur = get_object_or_404(Fournisseur, id=pk)
        form = FournisseurForm(instance=fournisseur)
        return render(request, 'fournisseur/edit.html', {
            'form': form,
            'fournisseur': fournisseur,
            'user': user
        })

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role not in ['DO']:
            #messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        fournisseur = get_object_or_404(Fournisseur, id=pk)
        form = FournisseurForm(request.POST, instance=fournisseur)
        if form.is_valid():
            form.save()
            messages.success(request, "Fournisseur modifié avec succès")
            return redirect('achatProcessApp:fournisseur_detail', pk=pk)
        
        return render(request, 'fournisseur/edit.html', {
            'form': form,
            'fournisseur': fournisseur,
            'user': user
        })


class DeleteFournisseurView(View):
    
    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role not in ['DO']:
            #messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        fournisseur = get_object_or_404(Fournisseur, id=pk)
        fournisseur.delete()
        messages.success(request, "Fournisseur supprimé avec succès")
        return redirect('achatProcessApp:list_fournisseurs')


# ========== HISTORIQUE ==========
class HistoriqueDetailView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        historique = get_object_or_404(Historique, id=pk)
        
        context = {
            'historique': historique,
            'user': user
        }
        return render(request, 'historique/detail.html', context)


class DemandeHistoriqueView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        
        demande = get_object_or_404(DemandeAchat, id=pk)
        historique = demande.historiques.all().order_by('-date_action')
        
        context = {
            'demande': demande,
            'historique': historique,
            'user': user
        }
        return render(request, 'historique/list.html', context)


# ========== STATS DG ==========
class StatsDGView(View):

    def get(self, request):
        user = check_session(request)
        if not user or user.role != 'DG':
            return redirect('achatProcessApp:dashboard')

        qs = DemandeAchat.objects.filter(user=user)
        total = qs.count()

        statuts_ec  = ['EN_ATTENTE_DO', 'EN_ATTENTE_DFCG', 'EN_ATTENTE_PRESIDENT', 'PARTIELLE']
        statuts_vl  = ['VALIDEE_DFCG', 'VALIDEE_PRESIDENT', 'BON_COMMANDE_GENERE', 'COMPLETEE']
        statuts_ref = ['REFUSEE_DO', 'REFUSEE_DFCG', 'REFUSEE_PRESIDENT']

        en_attente  = qs.filter(statut__in=statuts_ec).count()
        validees    = qs.filter(statut__in=statuts_vl).count()
        refusees    = qs.filter(statut__in=statuts_ref).count()
        a_reprendre = qs.filter(statut='A_REPRENDRE').count()
        bc_generes  = qs.filter(statut='BON_COMMANDE_GENERE').count()
        completees  = qs.filter(statut='COMPLETEE').count()

        montant_total     = qs.aggregate(t=Sum('montant'))['t'] or Decimal('0')
        montant_valide    = qs.filter(statut__in=statuts_vl).aggregate(t=Sum('montant'))['t'] or Decimal('0')
        montant_attente   = qs.filter(statut__in=statuts_ec).aggregate(t=Sum('montant'))['t'] or Decimal('0')
        montant_refuse    = qs.filter(statut__in=statuts_ref).aggregate(t=Sum('montant'))['t'] or Decimal('0')

        taux_validation = round(validees / total * 100, 1) if total else 0
        taux_refus      = round(refusees / total * 100, 1) if total else 0

        # Donut statuts
        statuts_labels = ['En attente', 'Validées', 'Refusées', 'À reprendre', 'BC Générés', 'Complétées']
        statuts_data   = [en_attente, validees - bc_generes - completees, refusees, a_reprendre, bc_generes, completees]

        # Donut type achat
        par_type = list(qs.values('type_achat').annotate(n=Count('id')))
        type_labels = [t['type_achat'] for t in par_type]
        type_data   = [t['n'] for t in par_type]

        # Donut urgence
        par_urgence = list(qs.values('urgence').annotate(n=Count('id')))
        urgence_labels = [u['urgence'] for u in par_urgence]
        urgence_data   = [u['n'] for u in par_urgence]

        # Donut type dépense
        par_depense = list(qs.exclude(type_depense__isnull=True).values('type_depense').annotate(n=Count('id')))
        depense_labels = [d['type_depense'] for d in par_depense]
        depense_data   = [d['n'] for d in par_depense]

        # Donut origine
        par_origine = list(qs.exclude(origine_achat__isnull=True).values('origine_achat').annotate(n=Count('id')))
        origine_labels = [o['origine_achat'] for o in par_origine]
        origine_data   = [o['n'] for o in par_origine]

        # Évolution mensuelle 12 mois
        start_12m = timezone.now() - timedelta(days=365)
        mensuel = (
            qs.filter(date_soumission__gte=start_12m)
            .annotate(mois=TruncMonth('date_soumission'))
            .values('mois')
            .annotate(count=Count('id'), montant_m=Sum('montant'))
            .order_by('mois')
        )
        mois_labels   = [item['mois'].strftime('%b %Y') for item in mensuel]
        mois_counts   = [item['count'] for item in mensuel]
        mois_montants = [float(item['montant_m'] or 0) for item in mensuel]

        # Montant par statut (barre horizontale)
        montant_statut_labels = ['En attente', 'Validées', 'Refusées']
        montant_statut_data   = [float(montant_attente), float(montant_valide), float(montant_refuse)]

        # Top 5 demandes par montant
        top5 = list(qs.order_by('-montant')[:5])

        # Demandes 30 derniers jours
        d30 = qs.filter(date_soumission__gte=timezone.now() - timedelta(days=30)).count()
        # Demandes 7 derniers jours
        d7  = qs.filter(date_soumission__gte=timezone.now() - timedelta(days=7)).count()

        art_prefetch = Prefetch(
            'articles',
            queryset=DemandeArticle.objects.order_by('id'),
            to_attr='articles_en_attente_dg'
        )
        demandes_qs = (
            qs.filter(statut__in=statuts_ec)
            .prefetch_related(art_prefetch)
            .order_by('-date_soumission')
        )
        demandes_validees_qs = (
            qs.filter(statut__in=statuts_vl)
            .prefetch_related(art_prefetch)
            .order_by('-date_soumission')
        )
        demandes_refusees_qs = (
            qs.filter(statut__in=statuts_ref + ['A_REPRENDRE'])
            .prefetch_related(art_prefetch)
            .order_by('-date_soumission')
        )

        context = {
            'user': user,
            'total': total, 'en_attente': en_attente, 'validees': validees,
            'refusees': refusees, 'a_reprendre': a_reprendre,
            'bc_generes': bc_generes, 'completees': completees,
            'montant_total': montant_total, 'montant_valide': montant_valide,
            'montant_attente': montant_attente, 'montant_refuse': montant_refuse,
            'taux_validation': taux_validation, 'taux_refus': taux_refus,
            'd30': d30, 'd7': d7,
            'statuts_labels_json':  json.dumps(statuts_labels),
            'statuts_data_json':    json.dumps(statuts_data),
            'type_labels_json':     json.dumps(type_labels),
            'type_data_json':       json.dumps(type_data),
            'urgence_labels_json':  json.dumps(urgence_labels),
            'urgence_data_json':    json.dumps(urgence_data),
            'depense_labels_json':  json.dumps(depense_labels),
            'depense_data_json':    json.dumps(depense_data),
            'origine_labels_json':  json.dumps(origine_labels),
            'origine_data_json':    json.dumps(origine_data),
            'mois_labels_json':     json.dumps(mois_labels),
            'mois_counts_json':     json.dumps(mois_counts),
            'mois_montants_json':   json.dumps(mois_montants),
            'montant_statut_labels_json': json.dumps(montant_statut_labels),
            'montant_statut_data_json':   json.dumps(montant_statut_data),
            'top5': top5,
            'demandes':          demandes_qs,
            'demandes_validees': demandes_validees_qs,
            'demandes_refusees': demandes_refusees_qs,
        }
        return render(request, 'demande_achat/dashboard_dg.html', context)


# ========== STATISTIQUES ==========
class StatistiquesView(View):
    
    
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        if not user.role in ['DO','DFCG', 'PRESIDENT']:
            
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        # Filtres
        filt_statut = request.GET.get('statut')
        filt_filiale = request.GET.get('filiale')
        filt_type = request.GET.get('type_achat')
        filt_urgence = request.GET.get('urgence')
        date_debut = request.GET.get('date_debut')
        date_fin = request.GET.get('date_fin')

        # === DONNÉES FILTRÉES (pour les cartes KPI et graphiques) ===
        qs = DemandeAchat.objects.all()

        if filt_statut:
            qs = qs.filter(statut=filt_statut)
        if filt_filiale:
            qs = qs.filter(user__filiale=filt_filiale)
        if filt_type:
            qs = qs.filter(type_achat=filt_type)
        if filt_urgence:
            qs = qs.filter(urgence=filt_urgence)
        if date_debut:
            qs = qs.filter(date_soumission__gte=date_debut)
        if date_fin:
            qs = qs.filter(date_soumission__lte=date_fin)

        # Calcul des KPI basé sur le queryset filtré
        statuts_validees = ['VALIDEE_DFCG', 'VALIDEE_PRESIDENT', 'BON_COMMANDE_GENERE', 'COMPLETEE']
        
        total_demandes = qs.count()
        validees = qs.filter(statut__in=statuts_validees).count()
        refusees = qs.filter(statut__startswith='REFUSEE').count()
        en_attente = qs.filter(statut__startswith='EN_ATTENTE').count()
        bon_de_commande_generees = qs.filter(statut__startswith='BON_COMMANDE_GENERE').count()
        
        montant_total = qs.aggregate(Sum('montant'))['montant__sum'] or Decimal('0')
        montant_validees = qs.filter(statut__in=statuts_validees).aggregate(Sum('montant'))['montant__sum'] or Decimal('0')
        
        date_limite = timezone.now() - timedelta(days=30)
        demandes_30j = qs.filter(date_soumission__gte=date_limite).count()

        par_type = qs.values('type_achat').annotate(count=Count('id'))
        par_urgence = qs.values('urgence').annotate(count=Count('id'))


        par_filiale_counts = qs.values('user__filiale').annotate(count=Count('id')).order_by('user__filiale')
        par_filiale_amounts = qs.values('user__filiale').annotate(total=Sum('montant')).order_by('user__filiale')

        filiales_labels = [item['user__filiale'] for item in par_filiale_counts]
        filiales_counts = [item['count'] for item in par_filiale_counts]
        filiales_amounts = [float(item['total'] or 0) for item in par_filiale_amounts]

        context = {
            'total_demandes': total_demandes,
            'validees': validees,
            'refusees': refusees,
            'en_attente': en_attente,
            'bon_de_commande_generees': bon_de_commande_generees,
            'montant_total': montant_total,
            'montant_validees': montant_validees,
            'par_type': par_type,
            'par_urgence': par_urgence,
            'demandes_30j': demandes_30j,
            'par_filiale_counts': par_filiale_counts,
            'par_filiale_amounts': par_filiale_amounts,
            'filiales_labels_json': json.dumps(filiales_labels),
            'filiales_counts_json': json.dumps(filiales_counts),
            'filiales_amounts_json': json.dumps(filiales_amounts),
            'filt_statut': filt_statut or '',
            'filt_filiale': filt_filiale or '',
            'filt_type': filt_type or '',
            'filt_urgence': filt_urgence or '',
            'filt_date_debut': date_debut or '',
            'filt_date_fin': date_fin or '',
            'user': user
        }
        return render(request, 'statistiques.html', context)


# ========== RAPPORT ==========
class RapportView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
    
        demandes = DemandeAchat.objects.all()
        
        date_debut = request.GET.get('date_debut')
        date_fin = request.GET.get('date_fin')
        
        if date_debut:
            demandes = demandes.filter(date_soumission__gte=date_debut)
        if date_fin:
            demandes = demandes.filter(date_soumission__lte=date_fin)
        
        context = {
            'demandes': demandes,
            'date_debut': date_debut,
            'date_fin': date_fin,
            'user': user
        }
        return render(request, 'rapport.html', context)


# ========== UTILISATEURS (ADMIN) ==========
class CreateUserView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role not in ['DO', 'PRESIDENT']:
            messages.error(request, "Accès refusé. Seul le DO ou le President peuvent créer des utilisateurs.")
            return redirect('achatProcessApp:dashboard')
        
        form = UserRegisterForm()
        return render(request, 'user/create.html', {'form': form, 'user': user})

    def post(self, request):
        user = check_session(request)
        if not user or user.role not in ['DO', 'PRESIDENT']:
            messages.error(request, "Accès refusé")
            return redirect('achatProcessApp:dashboard')
        
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Utilisateur créé avec succès")
            return redirect('achatProcessApp:list_users')
        
        return render(request, 'user/create.html', {'form': form, 'user': user})


class UserListView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user or user.role not in ['DO', 'PRESIDENT']:
            
            return redirect('achatProcessApp:dashboard')
        
        users = User.objects.all().order_by('filiale', 'role')
        
        context = {
            'users': users,
            'user': user
        }
        return render(request, 'user/list.html', context)


class EditUserView(View):
    
    def get(self, request, pk):
        user = check_session(request)
        if not user or user.role not in ['DO', 'PRESIDENT']:
            
            return redirect('achatProcessApp:dashboard')
        
        user_to_edit = get_object_or_404(User, id=pk)
        form = UserUpdateForm(instance=user_to_edit)
        return render(request, 'user/edit.html', {
            'form': form,
            'user_to_edit': user_to_edit,
            'user': user
        })

    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role not in ['DO', 'PRESIDENT']:
            
            return redirect('achatProcessApp:dashboard')
        
        user_to_edit = get_object_or_404(User, id=pk)
        form = UserUpdateForm(request.POST, instance=user_to_edit)
        if form.is_valid():
            form.save()
            messages.success(request, "Utilisateur modifié avec succès")
            return redirect('achatProcessApp:list_users')
        
        return render(request, 'user/edit.html', {
            'form': form,
            'user_to_edit': user_to_edit,
            'user': user
        })


class DeleteUserView(View):
   
    def post(self, request, pk):
        user = check_session(request)
        if not user or user.role not in ['DO', 'PRESIDENT']:
        
            return redirect('achatProcessApp:dashboard')
        
        user_to_delete = get_object_or_404(User, id=pk)
        user_to_delete.delete()
        messages.success(request, "Utilisateur supprimé avec succès")
        return redirect('achatProcessApp:list_users')


# ========== PAGE D'ACCUEIL ==========
class IndexView(View):
    
    def get(self, request):
        user = check_session(request)
        if not user:
            return redirect('achatProcessApp:login')
        return render(request, 'accueille.html', {'current_user': user})
    
    
@csrf_exempt
def assistant_achat_chat(request):
    if request.method=="POST":
        data=json.loads(request.body)
        user_message=data.get("message", "")
        reply= chat_with_assistant(user_message)
        return JsonResponse({'reply': reply})
    


@require_GET
def analyse_ia_demande(request, pk):
    
    user = check_session(request)
    
    if not user or user.role not in ['DG', 'DO', 'PRESIDENT']:
        return JsonResponse({'erreur': "Accès refusé"}, status=403)
    try:
        demande = DemandeAchat.objects.get(pk=pk)
        article = demande.articles.first()
        if not article:
            return JsonResponse({'erreur': 'Aucun article associé à cette demande'}, status=404)

        try:
            resultat = verifier_prix_ia(article.id)
        except Exception as e:
            resultat = {'erreur': str(e)}

        resultat['designation'] = article.nom_article
        resultat['prix_unitaire'] = article.prix_unitaire
        return JsonResponse(resultat)
    except Exception as e:
        return JsonResponse({'erreur': str(e)}, status=500)


@require_GET
def analyse_ia_article(request, pk):
    user = check_session(request)

    if not user or user.role not in ['DG', 'DO', 'PRESIDENT']:
        return JsonResponse({'erreur': "Accès refusé"}, status=403)

    try:
        article = DemandeArticle.objects.select_related('demande').get(pk=pk)
        resultat = verifier_prix_ia(article.id)
        resultat['designation'] = article.nom_article
        resultat['prix_unitaire'] = article.prix_unitaire
        resultat['quantite'] = article.quantite
        return JsonResponse(resultat)
    except Exception as e:
        return JsonResponse({'erreur': str(e)}, status=500)
