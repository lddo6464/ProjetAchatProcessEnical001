
import json
import re
from django.conf import settings
from langchain_groq import ChatGroq
from tavily import TavilyClient
from .models import DemandeAchat, DemandeArticle

tavily_client = TavilyClient(api_key=settings.TAVILY_API_KEY)

llm = ChatGroq(
    model="qwen/qwen3-32b",
    temperature=0.1,
    max_tokens=1024,
    reasoning_format="parsed",
    timeout=30,
    max_retries=2,
    groq_api_key=settings.GROQ_API_KEY,
)

PRICE_PATTERN = re.compile(r"(\d[\d\s\.,]{2,})\s*(FCFA|F\s*CFA|XOF)", re.IGNORECASE)

def _extract_prices(text: str):
    text = text or ""
    return [f"{m[0].strip()} {m[1].upper()}" for m in PRICE_PATTERN.findall(text)]

def verifier_prix_ia(article_id: int):
    try:
        article = DemandeArticle.objects.get(pk=article_id)
    except DemandeArticle.DoesNotExist:
        return {"erreur": "Article non trouvé"}

    try:
        query = f"{article.nom_article} prix FCFA Côte d'Ivoire"
        search_response = tavily_client.search(
            query=query,
            search_depth="advanced",
            max_results=5
        )
        raw_results = search_response.get("results", [])
    except Exception as e:
        return {
            "prix_marche_estime": "N/A",
            "ecart_pourcentage": "N/A",
            "liens_sources": [],
            "analyse": f"Recherche web indisponible: {e}",
            "decision": "A_VERIFIER",
        }

    sources = []
    allowed_urls = []
    for r in raw_results:
        url = (r.get("url") or "").strip()
        if not url:
            continue
        content = r.get("content") or ""
        prices = _extract_prices(content)
        sources.append({
            "url": url,
            "title": r.get("title") or "",
            "prix_detectes": prices[:5],
            "extrait": content[:500]
        })
        allowed_urls.append(url)

    if not sources:
        return {
            "prix_marche_estime": "N/A",
            "ecart_pourcentage": "N/A",
            "liens_sources": [],
            "analyse": "Aucune source web exploitable trouvée.",
            "decision": "A_VERIFIER",
        }

    system_prompt = f"""
Tu es un auditeur achats. Utilise UNIQUEMENT les données ci-dessous (issues de Tavily) :

{json.dumps(sources, ensure_ascii=False, indent=2)}

Règles:
1) Interdiction d'inventer des URLs, prix, boutiques, ou faits.
2) 'liens_sources' doit contenir seulement des URLs présentes dans les sources.
3) Si les données ne suffisent pas: prix_marche_estime="N/A", ecart_pourcentage="N/A", decision="A_VERIFIER", liens_sources=[].
4) Réponds en JSON strict uniquement.

Format:
{{
  "prix_marche_estime": "...",
  "ecart_pourcentage": "...",
  "liens_sources": ["https://..."],
  "analyse": "...",
  "decision": "ACCEPTER|NEGOCIER|REFUSER|A_VERIFIER"
}}
"""

    user_prompt = (
        f"Produit: {article.nom_article}\n"
        f"Prix employé: {article.prix_unitaire} FCFA\n"
        "Compare avec les prix détectés dans les sources et donne la décision."
    )

    try:
        ai_msg = llm.invoke([("system", system_prompt), ("human", user_prompt)])
        content = (ai_msg.content if hasattr(ai_msg, "content") else str(ai_msg))
        content = content.replace("```json", "").replace("```", "").strip()

        try:
            res = json.loads(content)
        except json.JSONDecodeError:
            match = re.search(r"\{[\s\S]*\}", content)
            if not match:
                raise ValueError("Réponse IA non JSON")
            res = json.loads(match.group(0))

        links = res.get("liens_sources", [])
        if not isinstance(links, list):
            links = []
        res["liens_sources"] = [u for u in links if u in allowed_urls]

        res["prix_marche_estime"] = (str(res.get("prix_marche_estime") or "").strip() or "N/A")
        res["ecart_pourcentage"] = (str(res.get("ecart_pourcentage") or "").strip() or "N/A")
        res["analyse"] = (str(res.get("analyse") or "").strip() or "Analyse indisponible.")
        res["decision"] = (str(res.get("decision") or "").strip().upper() or "A_VERIFIER")

        return res

    except Exception as e:
        return {
            "erreur": "Échec de l'analyse IA" + str(e),
            "details": str(e),
        }





#----------------------------------------------------------#
# # ...existing code...
# import json
# import re
# from django.conf import settings
# from langchain_groq import ChatGroq
# from tavily import TavilyClient
# from .models import DemandeAchat

# tavily_client = TavilyClient(api_key=settings.TAVILY_API_KEY)

# llm = ChatGroq(
#     model="qwen/qwen3-32b",
#     temperature=0.1,
#     max_tokens=1024,
#     reasoning_format="parsed",
#     timeout=30,
#     max_retries=2,
#     groq_api_key=settings.GROQ_API_KEY,
# )

# PRICE_PATTERN = re.compile(r"(\d[\d\s\.,]{2,})\s*(FCFA|F\s*CFA|XOF)", re.IGNORECASE)

# def _extract_prices(text: str):
#     text = text or ""
#     return [f"{m[0].strip()} {m[1].upper()}" for m in PRICE_PATTERN.findall(text)]

# def _safe_text(v, default="N/A"):
#     s = str(v).strip() if v is not None else ""
#     return s if s else default

# def verifier_prix_ia(demande_id: int):
#     try:
#         demande = DemandeAchat.objects.get(pk=demande_id)
#     except DemandeAchat.DoesNotExist:
#         return {"erreur": "Demande d'achat non trouvée"}

#     # 1) Tavily search
#     try:
#         query = f"{demande.designation} prix FCFA Côte d'Ivoire"
#         response = tavily_client.search(
#             query=query,
#             search_depth="advanced",
#             max_results=5
#         )
#         raw_results = response.get("results", []) if isinstance(response, dict) else []
#     except Exception as e:
#         return {
#             "prix_marche_estime": "N/A",
#             "ecart_pourcentage": "N/A",
#             "liens_sources": [],
#             "analyse": f"Recherche Tavily indisponible: {e}",
#             "decision": "A_VERIFIER",
#         }

#     sources = []
#     allowed_urls = set()
#     for r in raw_results:
#         url = (r.get("url") or "").strip()
#         if not url:
#             continue
#         content = r.get("content") or ""
#         sources.append({
#             "url": url,
#             "title": (r.get("title") or "").strip(),
#             "prix_detectes": _extract_prices(content)[:5],
#             "extrait": content[:600],
#         })
#         allowed_urls.add(url)

#     if not sources:
#         return {
#             "prix_marche_estime": "N/A",
#             "ecart_pourcentage": "N/A",
#             "liens_sources": [],
#             "analyse": "Aucune source exploitable retournée par Tavily.",
#             "decision": "A_VERIFIER",
#         }

#     # 2) LLM strictly grounded on Tavily sources
#     system_prompt = f"""
# Tu es un auditeur achats.
# Utilise UNIQUEMENT les sources suivantes :
# {json.dumps(sources, ensure_ascii=False)}

# Règles obligatoires:
# - Interdiction d'inventer URL/prix/faits.
# - "liens_sources" doit contenir seulement des URL présentes dans les sources.
# - Si insuffisant : prix_marche_estime="N/A", ecart_pourcentage="N/A", decision="A_VERIFIER", liens_sources=[].
# - Répondre en JSON strict uniquement.

# Format attendu:
# {{
#   "designation": "...",
#   "prix_unitaire": "...",
#   "prix_marche_estime": "...",
#   "ecart_pourcentage": "...",
#   "liens_sources": ["https://..."],
#   "analyse": "...",
#   "decision": "ACCEPTER|NEGOCIER|REFUSER|A_VERIFIER"
# }}
# """

#     user_prompt = (
#         f"Produit: {demande.designation}\n"
#         f"Prix employé: {demande.prix_unitaire} FCFA\n"
#         "Fais l'analyse."
#     )

#     try:
#         ai_msg = llm.invoke([("system", system_prompt), ("human", user_prompt)])
#         raw_content = ai_msg.content if hasattr(ai_msg, "content") else ai_msg
#         content = str(raw_content).replace("```json", "").replace("```", "").strip()

#         try:
#             res = json.loads(content)
#         except json.JSONDecodeError:
#             m = re.search(r"\{[\s\S]*\}", content)
#             if not m:
#                 raise ValueError(f"Réponse IA non JSON: {content[:400]}")
#             res = json.loads(m.group(0))

#         if not isinstance(res, dict):
#             raise ValueError("Format IA inattendu (dict attendu).")

#         # 3) Sanitize + anti-URL inventée
#         links = res.get("liens_sources", [])
#         if not isinstance(links, list):
#             links = []
#         links = [u for u in links if isinstance(u, str) and u in allowed_urls]

#         decision = _safe_text(res.get("decision"), "A_VERIFIER").upper()
#         if decision not in {"ACCEPTER", "NEGOCIER", "REFUSER", "A_VERIFIER"}:
#             decision = "A_VERIFIER"

#         return {
#             "designation": _safe_text(res.get("designation"), demande.designation),
#             "prix_unitaire": _safe_text(res.get("prix_unitaire"), str(demande.prix_unitaire)),
#             "prix_marche_estime": _safe_text(res.get("prix_marche_estime"), "N/A"),
#             "ecart_pourcentage": _safe_text(res.get("ecart_pourcentage"), "N/A"),
#             "liens_sources": links,
#             "analyse": _safe_text(res.get("analyse"), "Analyse indisponible."),
#             "decision": decision,
#         }

#     except Exception as e:
#         return {
#             "erreur": "Échec de l'analyse IA",
#             "details": str(e),
#         }
        
# ...existing code...









#---------------%%%%%%%%%%%%%%%%%%%%%%%%%__________________________
# import json
# import re
# from django.conf import settings
# from langchain_groq import ChatGroq
# from tavily import TavilyClient
# from .models import DemandeAchat

# tavily_client = TavilyClient(api_key=settings.TAVILY_API_KEY)

# llm = ChatGroq(
#     model="qwen/qwen3-32b",
#     temperature=0.1,
#       max_tokens=1024,
#       reasoning_format="parsed",
#     #   timeout=30,
#       max_retries=2,
#     groq_api_key=settings.GROQ_API_KEY,
# )

# def verifier_prix_ia(demande_id: int):
#     try:
#         demande = DemandeAchat.objects.get(pk=demande_id)
#     except DemandeAchat.DoesNotExist:
#         return {"erreur": "Demande d'achat non trouvée"}

#     try:
       
#         # requete_search = f"jumia.ci OR jiji.ci OR  facebook.com prix {demande.designation} FCFA Côte d'Ivoire"
#         # search_response = tavily_client.search(query=requete_search, search_depth="smart", max_results=3)
#         requete_search = f"prix actuel {demande.designation} en FCFA Côte d'Ivoire"
#         search_response = tavily_client.search(query=requete_search, search_depth="smart", max_results=3)
        
        
#         raw_results = search_response.get('results', [])
       
#         urls_reelles = [r['url'] for r in raw_results]
#         context_web = "\n".join([f"SOURCE: {r['url']}\nCONTENU: {r['content']}" for r in raw_results])
#     except Exception as e:
#         context_web = "INDISPONIBLE : Erreur de connexion au web."
#         urls_reelles = []

#     system_prompt = f"""
#     Tu es un Auditeur strict spécialisé dans les prix en Côte d'Ivoire. 
#     Tu as INTERDICTION d'inventer des prix ou des liens.

#     CONTEXTE RÉEL DU WEB :
#     {context_web}

#     DEMANDE À VÉRIFIER :
#     Produit : {demande.designation}
#     Prix proposé : {demande.prix_unitaire} FCFA

#     RÈGLES CRUCIALES :
#     1. Si {context_web} est vide, réponds que tu ne peux pas vérifier.
#     2. N'utilise QUE les prix mentionnés dans le CONTEXTE RÉEL.
#     3. Si le prix proposé est INFÉRIEUR au prix du marché, ta décision doit être "ACCEPTER" (c'est une économie).
#     4. Ton JSON doit contenir UNIQUEMENT les URLs présentes dans cette liste : {urls_reelles}.

#     RÉPONDS AU FORMAT JSON :
#     {{
#       "prix_marche_estime": "Le prix moyen trouvé dans le contexte",
#       "ecart_pourcentage": "Calcul précis (Positif si plus cher, Négatif si moins cher)",
#       "liens_sources": ["Seulement les URLs fournies dans le contexte"],
#       "analyse": "Justification basée uniquement sur les sources citées",
#       "decision": "ACCEPTER | NEGOCIER | REFUSER"
#     }}
#     """

#     try:
#         ai_msg = llm.invoke([("system", system_prompt)])
#         content = ai_msg.content.replace("```json", "").replace("```", "").strip()
        
        
#         try:
#             res = json.loads(content)
#         except:
#             match = re.search(r"\{[\s\S]*\}", content)
#             res = json.loads(match.group(0))

        
#         res['liens_sources'] = [link for link in res.get('liens_sources', []) if link in urls_reelles]
        
#         return res

#     except Exception as e:
#         return {"erreur": "Analyse impossible", "details": str(e)}
    
    
#------------------------------------------------------------------#   

# import json
# import re
# from django.conf import settings
# from langchain_groq import ChatGroq
# from tavily import TavilyClient
# from .models import DemandeAchat

# # Initialisation des clients
# tavily_client = TavilyClient(api_key=settings.TAVILY_API_KEY)

# llm = ChatGroq(
#     model="qwen/qwen3-32b",
#     temperature=0.1,
#     max_tokens=1024,
#     reasoning_format="parsed",
#     timeout=30,
#     max_retries=2,
#     groq_api_key=settings.GROQ_API_KEY,
# )

# def verifier_prix_ia(demande_id: int):
    
#     try:
#         demande = DemandeAchat.objects.get(pk=demande_id)
#     except DemandeAchat.DoesNotExist:
#         return {"erreur": "Demande d'achat non trouvée"}

    
#     context_web = "Aucune donnée web trouvée."
#     try:
#         requete_search = f"prix actuel {demande.designation} en FCFA Côte d'Ivoire"
#         search_response = tavily_client.search(query=requete_search, search_depth="smart", max_results=3)
#         print("Résultats de la recherche web :", search_response)
        
        
#         sources = []
#         for result in search_response.get('results', []):
#             sources.append(f"Source: {result['url']}\nContenu: {result['content'][:500]}")
#         context_web = "\n---\n".join(sources)
#     except Exception as e:
#         context_web = f"Erreur de connexion lors de la recherche web : {str(e)}"

#     system_prompt = (
#         f"""
#         Tu es un Auditeur Senior en Achats basé en Côte d'Ivoire. Ta mission est de détecter les surfacturations.
        
#         DONNÉES DU WEB (CONTEXTE) :
#         {context_web}
        
#         DEMANDE À ANALYSER :
#         Produit : {demande.designation}
#         Prix proposé par l'employé : {demande.prix_unitaire} FCFA

#         INSTRUCTIONS STRICTES :
#         1. Compare le prix proposé avec les prix trouvés sur le web.
#         2. Calcule l'écart en pourcentage : ((Prix Employé - Prix Marché) / Prix Marché) * 100.
#         3. Cite explicitement les liens URL utilisés pour ton estimation.
#         4. Règle de décision : 
#            - ACCEPTER si l'écart est < 10%.
#            - NEGOCIER si l'écart est entre 10% et 25%.
#            - REFUSER si l'écart est > 25% ou si le produit semble suspect.
        
#         CONSIGNE URL : Tu dois UNIQUEMENT utiliser les liens fournis dans "SOURCES DISPONIBLES". 
#         Ne génère aucun autre lien. Si aucun lien n'est disponible, laisse la liste vide [].
#         RÉPONDS UNIQUEMENT AU FORMAT JSON SUIVANT :
        
#         {{
#           "prix_marche_estime": "valeur en FCFA",
#           "ecart_pourcentage": "valeur %",
#           "liens_sources": ["url1", "url2"] avec le nom de la source,
#           "analyse": "Explication détaillée de la comparaison avec les sources",
#           "decision": "ACCEPTER | NEGOCIER | REFUSER"
#         }}
#         """
#     )

#     user_prompt = f"Analyse cette demande : {demande.designation} à {demande.prix_unitaire} FCFA."

#     try:
#         messages = [
#             ("system", system_prompt),
#             ("human", user_prompt),
#         ]
#         ai_msg = llm.invoke(messages)
#         content = ai_msg.content if hasattr(ai_msg, "content") else str(ai_msg)
        
#         content = content.replace("```json", "").replace("```", "").strip()
        
#         try:
#             return json.loads(content)
#         except json.JSONDecodeError:
            
#             match = re.search(r"\{[\s\S]*\}", content)
#             if match:
#                 return json.loads(match.group(0))
#             raise ValueError("Réponse IA non structurée")

#     except Exception as e:
#         return {
#             "erreur": "Échec de l'analyse IA",
#             "details": str(e),
#             "raw_output": content if 'content' in locals() else None
#         }
        
        
#***********************************************************************#        
        
# import json
# import re
# from langchain_groq import ChatGroq
# from django.conf import settings
# from .models import DemandeAchat
# from tavily import TavilyClient

# # from langchain_community.tools.tavily_search import TavilyAnswer

# # from langchain_community.utilities.tavily_search import TavilySearchAPIWrapper


# tavelyclient = TavilyClient(api_key=settings.TAVILY_API_KEY)

# llm = ChatGroq(
#     model="qwen/qwen3-32b",
#     temperature=0.2,
#     max_tokens=512,
#     reasoning_format="parsed",
#     timeout=30,
#     max_retries=2,
#     groq_api_key=settings.GROQ_API_KEY,
# )

# def verifier_prix_ia(demande_id=int):
#     try:
        
#         demande = DemandeAchat.objects.get(pk=demande_id)
#         requete_research = f"Prix du marché pour {demande.designation} en Côte d'Ivoire"
#         search_results_web = tavelyclient.search(requete_research)
#     except DemandeAchat.DoesNotExist:
#         return {"erreur": "Demande d'achat non trouvée"}    
#     system_prompt = (
#         """
#         En tant qu'expert en achats en Côte d'Ivoire, analyse cette demande basée sur les données du extraintes du web:
#         {search_results_web}
        
#         Produit : {demande.designation}
#         Prix proposé par l'employé : {demande.prix_unitaire} FCFA
#         Analyse la demande suivante et compare le prix proposé avec les prix du marché.
#         Réponds uniquement par un objet JSON, sans texte avant ou après, et sans balises markdown.
        
#         Réponds uniquement au format JSON :
#         {{
#           "prix_marche_estime": "valeur",
#           "analyse": "explication courte",
#           "decision": "ACCEPTER | NEGOCIER | REFUSER"
#         }}
#         """
#     )
#     user_prompt = f"Produit : {demande.designation}\nPrix proposé par l'employé : {demande.prix_unitaire} FCFA"
#     messages = [
#         ("system", system_prompt.format(demande=demande, search_results_web=search_results_web,)),
#         ("human", user_prompt),
#     ]
#     ai_msg = llm.invoke(messages)
#     content = ai_msg.content if hasattr(ai_msg, "content") else str(ai_msg)
#     content = str(content).replace("```json", "").replace("```", "").strip()
    
#     try:
        
#         # content = content.replace('```json', '').replace('```', '').strip()
#         return json.loads(content)
#     except json.JSONDecodeError:
        
#         pass
#     match = re.search(r"\{[\s\S]*\}", content)
#     if match:
#         try:
#             return json.loads(match.group(0))
#         except json.JSONDecodeError:
#             pass
#     return {
#         "erreur": "L'IA n'a pas pu générer une réponse propre",
#         "raw": content
#     }    
        
    # except Exception as e:
    #     return {"erreur": f"L'IA n'a pas pu générer une réponse propre : {str(e)}", "raw": content}
    
    

