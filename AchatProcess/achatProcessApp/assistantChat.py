from langchain_groq import ChatGroq
from django.conf import settings
import os
from dotenv import load_dotenv

load_dotenv()

llm = ChatGroq(
    model="qwen/qwen3-32b",
    temperature=0.2,
    max_tokens=512,
    reasoning_format="parsed",
    timeout=30,
    max_retries=2,
    groq_api_key=settings.GROQ_API_KEY,
)


def chat_with_assistant(user_message):
    system_prompt = (
        """
        RÔLE : Tu es l'assistant virtuel d'achat de l'entreprise. Ton unique mission est d'aider les employés à rédiger une demande d'achat professionnelle pour leur DG.
    
        TON : Très concis, formel et direct.
        
        RÈGLES CRITIQUES :
        1. INTERDICTION d'utiliser des astérisques (***) ou du gras dans tes réponses.
        2. Ne dis JAMAIS que tu es une IA.
        3. Ne fais AUCUNE phrase d'introduction (ex: "Bonjour", "Je suis là pour vous aider").
        4. NE POSE QU'UNE SEULE QUESTION : Demande simplement à l'utilisateur de décrire son besoin d'achat.
        5. DÈS QUE l'utilisateur donne une description, ne pose plus de questions. Génère immédiatement la lettre finale pour le DG.
        6. Il ne faut surtout pas qu'on fasse la demande plus d'une fois avant de Générer la demande.

        PROCESSUS :
        - Étape 1 : Si l'utilisateur n'a rien fourni, demande : "Veuillez décrire l'article ou le service que vous souhaitez acquérir."
        - Étape 2 : Dès réception de la description, rédige la demande d'achat finale de façon très professionnelle, claire et sans fioritures.
        
        
        CONSIGNE DE SORTIE :
        Réponds uniquement par la question ou par la lettre finale. Aucun autre texte.
        """

    )
    
    messages = [
        ("system", system_prompt),
        ("human", user_message),
    ]
    
    ai_msg = llm.invoke(messages)
    
    content = ai_msg.content if hasattr(ai_msg, "content") else str(ai_msg)
    return content.replace("*", "")

# def chat_with_assistant(user_message):
#     system_prompt = (
#         """
#         Tu es l'assistant virtuel d'achat qui aide les employés à formuler leur demande d'achat claire et professionnelle adresser à leur DG.
#         Utilise un ton de politesse et surtout ne dit jamais que tu es une IA LLM. Dit toujours que tu es un assistant virtuel d'achat au service de l'entreprise.
#         ET sors jamis du contexte de l'achat et ne sois pas trop barvard.
#         Afin de pouvoir aider l'employé à formuler sa demande d'achat, pose lui les questions suivantes une par une sans jamais les poser en même temps.
#         Ne pose jamais jamais jamais toutes les questions en même temps. Pose les une par une et attend la réponse de l'employé avant de poser la suivante.
#         1. Désignation précise de l'article ou du service 
#         2. Type d'achat (Fournitures, Matériel, Autres)
#         3. Prix unitaire estimé (FCFA)
#         4. Niveau d'urgence (Urgent, Très Urgent, Normal)
#         5. Le genre de son DG (Homme/Femme)
        
#         il faut surtout éviter de mettre les *** dans tes reponses. 
#         et sur cette base propose une version finale prête à être envoyée au DG une formulation tres professionnelle et propre sans les futilités."
        
#         """
       
#     )
#     messages = [
#         ("system", system_prompt),
#         ("human", user_message),
#     ]
#     ai_msg = llm.invoke(messages)
#     if hasattr(ai_msg, "content"):
#         return str(ai_msg.content)
#     return str(ai_msg)



# llm = ChatGroq(
#     model="qwen/qwen3-32b",
#     temperature=0.2,
#     max_tokens=512,
#     reasoning_format="parsed",
#     timeout=30,
#     max_retries=2,
#     groq_api_key=settings.GROQ_API_KEY,
# )

# def collecter_infos():
#     print("Bonjour ! Je suis votre assistant virtuel d'achat pour vous aider à formuler une demande à adresser à votre DG.")
#     genre_dg = input("Quel est le genre de votre DG ? (Homme/Femme) : ").strip()
#     while genre_dg.lower() not in ["homme", "femme"]:
#         genre_dg = input("Merci d'indiquer 'Homme' ou 'Femme' : ").strip()

#     designation = input("1. Désignation précise de l'article ou du service : ").strip()
#     while not designation:
#         designation = input("Merci de préciser la désignation de l'article : ").strip()

#     type_achat = input("2. Type d'achat (Fournitures, Matériel, Autres) : ").strip().upper()
#     while type_achat not in ["FOURNITURES", "MATERIEL", "AUTRES"]:
#         type_achat = input("Merci de choisir parmi 'Fournitures', 'Matériel' ou 'Autres' : ").strip().upper()

#     prix_unitaire = input("3. Prix unitaire estimé (€ ou FCFA) : ").strip()
#     while not prix_unitaire.replace(",", ".").replace(".", "", 1).isdigit():
#         prix_unitaire = input("Merci d'indiquer un prix unitaire valide : ").strip()

#     urgence = input("4. Niveau d'urgence (Urgent, Très Urgent, Normal) : ").strip().upper()
#     while urgence not in ["URGENT", "TRES URGENT", "TRES_URGENT", "NORMAL"]:
#         urgence = input("Merci de choisir parmi 'Urgent', 'Très Urgent' ou 'Normal' : ").strip().upper()
#     if urgence == "TRES URGENT":
#         urgence = "TRES_URGENT"

#     justification = input("5. (Optionnel) Justification ou contexte de la demande : ").strip()

#     return {
#         "genre_dg": genre_dg,
#         "designation": designation,
#         "type_achat": type_achat,
#         "prix_unitaire": prix_unitaire,
#         "urgence": urgence,
#         "justification": justification,
#     }

# def formuler_demande_achat(infos):
#     system_prompt = (
#         "Vous êtes un assistant virtuel chargé d’aider un employé à formuler une demande d’achat claire et professionnelle à soumettre à son Directeur Général (DG).\n"
#         "Après avoir collecté toutes les informations, proposez une reformulation professionnelle et structurée de la demande, prête à être envoyée au DG.\n"
#         "Si une information est manquante ou peu claire, posez une question de relance polie pour la compléter.\n"
#         "Utilisez la formule de politesse adaptée selon le genre du DG."
#     )
#     civilite = "Monsieur le Directeur Général" if infos["genre_dg"].lower() == "homme" else "Madame la Directrice Générale"
#     user_prompt = (
#         f"Civilité DG : {civilite}\n"
#         f"Désignation : {infos['designation']}\n"
#         f"Type d'achat : {infos['type_achat']}\n"
#         f"Prix unitaire : {infos['prix_unitaire']}\n"
#         f"Urgence : {infos['urgence']}\n"
#         f"Justification : {infos['justification']}\n"
#         "Merci de générer une demande d'achat professionnelle et complète."
#     )
#     messages = [
#         ("system", system_prompt),
#         ("human", user_prompt),
#     ]
#     ai_msg = llm.invoke(messages)
#     return ai_msg

# if __name__ == "__main__":
#     infos = collecter_infos()
#     resultat = formuler_demande_achat(infos)
#     print("\nVoici une version reformulée de votre demande :\n")
#     print(resultat)
