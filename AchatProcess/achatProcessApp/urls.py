from django.urls import path
from . import views

app_name = 'achatProcessApp'

urlpatterns = [
    
    # ========== AUTHENTIFICATION ==========
    path('', views.LoginView.as_view(), name='login'),
    path('register/', views.RegisterView.as_view(), name='register'),

    # ========== PAGE D'ACCUEIL ==========
    path('accueil/', views.IndexView.as_view(), name='index'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    
    # ========== DASHBOARD ==========
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    
    # ========== DEMANDES D'ACHAT ==========
    path('demande/create/', views.CreateDemandeView.as_view(), name='create_demande'),
    path('demande/list/', views.DemandeListView.as_view(), name='list_demandes'),
    path('demande/<int:pk>/', views.DemandeDetailView.as_view(), name='demande_detail'),
    path('demande/<int:pk>/edit/', views.EditDemandeView.as_view(), name='edit_demande'),
    path('demande/<int:pk>/delete/', views.DeleteDemandeView.as_view(), name='delete_demande'),
    
    # ========== VALIDATIONS ==========
    # NB: DG est createur de demandes, plus validateur. Aucune route DG-validateur.
    path('demande/<int:pk>/valider-do/', views.ValidateDOView.as_view(), name='validate_do'),
    path('demande/<int:pk>/refuser-do/', views.RejectDOView.as_view(), name='reject_do'),
    path('article/<int:pk>/valider-do/', views.ValidateDOArticleView.as_view(), name='validate_do_article'),
    path('article/<int:pk>/refuser-do/', views.RejectDOArticleView.as_view(), name='reject_do_article'),
    path('article/<int:pk>/modifier-do/', views.EditDOArticleView.as_view(), name='edit_do_article'),
    
    # ========== VALIDATIONS DFG (NOUVEAU) ==========
    path('demande/<int:pk>/valider-dfg/', views.ValidateDFGView.as_view(), name='validate_dfg'),
    path('demande/<int:pk>/refuser-dfg/', views.RejectDFGView.as_view(), name='reject_dfg'),
    path('article/<int:pk>/valider-dfg/', views.ValidateDFGArticleView.as_view(), name='validate_dfg_article'),
    path('article/<int:pk>/refuser-dfg/', views.RejectDFGArticleView.as_view(), name='reject_dfg_article'),
    
    path('demande/<int:pk>/valider-president/', views.ValidatePresidentView.as_view(), name='validate_president'),
    path('demande/<int:pk>/refuser-president/', views.RejectPresidentView.as_view(), name='reject_president'),
    path('article/<int:pk>/valider-president/', views.ValidatePresidentArticleView.as_view(), name='validate_president_article'),
    path('article/<int:pk>/refuser-president/', views.RejectPresidentArticleView.as_view(), name='reject_president_article'),
    path('article/<int:pk>/modifier-president/', views.EditPresidentArticleView.as_view(), name='edit_president_article'),
    
    # ========== LISTES DE VALIDATIONS ==========
    path('validations/do/', views.ListValidationDOView.as_view(), name='list_validations_do'),
    path('validations/dfg/', views.ListValidationDFGView.as_view(), name='list_validations_dfg'),
    path('validations/president/', views.ListValidationPresidentView.as_view(), name='list_validations_president'),
    
    # ========== LISTES COMPLÈTES ==========
    path('demandes/toutes/', views.ListTousDemandesView.as_view(), name='list_tous_demandes'),
    
    
    # ========== BON DE COMMANDE ==========
    path('demande/<int:pk>/generer-bc/', views.GenerateBonCommandeView.as_view(), name='generate_bc'),
    path('bc/<int:pk>/telecharger/', views.TelechargerBCView.as_view(), name='telecharger_bc'),
    path('bc/<int:pk>/', views.BonCommandeDetailView.as_view(), name='bon_commande_detail'),
    path('bc/list/', views.BonCommandeListView.as_view(), name='list_bc'),
    
    # ========== FOURNISSEURS ==========
    path('fournisseur/create/', views.CreateFournisseurView.as_view(), name='create_fournisseur'),
    path('fournisseur/list/', views.FournisseurListView.as_view(), name='list_fournisseurs'),
    path('fournisseur/<int:pk>/', views.FournisseurDetailView.as_view(), name='fournisseur_detail'),
    path('fournisseur/<int:pk>/edit/', views.EditFournisseurView.as_view(), name='edit_fournisseur'),
    path('fournisseur/<int:pk>/delete/', views.DeleteFournisseurView.as_view(), name='delete_fournisseur'),
    
    # ========== HISTORIQUE ==========
    path('historique/<int:pk>/', views.HistoriqueDetailView.as_view(), name='historique_detail'),
    path('demande/<int:pk>/historique/', views.DemandeHistoriqueView.as_view(), name='demande_historique'),
    
    # ========== STATISTIQUES & RAPPORTS ==========
    path('statistiques/', views.StatistiquesView.as_view(), name='statistiques'),
    path('stats/dg/', views.StatsDGView.as_view(), name='stats_dg'),
    path('rapport/', views.RapportView.as_view(), name='rapport'),
    path('rapport/dg/', views.RapportDGView.as_view(), name='list_rapports'),
    path('rapport/president/', views.RapportPresidentView.as_view(), name='list_rapports_president'),
    
    # ========== UTILISATEURS (ADMIN) ==========
    path('utilisateur/create/', views.CreateUserView.as_view(), name='create_user'),
    path('utilisateur/list/', views.UserListView.as_view(), name='list_users'),
    path('utilisateur/<int:pk>/edit/', views.EditUserView.as_view(), name='edit_user'),
    path('utilisateur/<int:pk>/delete/', views.DeleteUserView.as_view(), name='delete_user'),
    path('utilisateur/profil/', views.ProfileView.as_view(), name='profile'),
    
    # ========== CHATBOT ACHAT ASSISTANT ==========
    path('assistant/chat/', views.assistant_achat_chat, name='assistant_achat_chat'),
    
    path('analyse-ia/<int:pk>/', views.analyse_ia_demande, name='analyse_ia_demande'),
    path('analyse-ia-article/<int:pk>/', views.analyse_ia_article, name='analyse_ia_article'),
]

