# Démo et présentation : Compliance Copilot

Durée conseillée : **15 minutes de présentation, puis 5 minutes de démo**, et les questions.
[À adapter au temps imposé par l'enseignant.]

---

## 1. Préparation la veille

1. Démarre tout (3 terminaux, venv activé) :

```powershell
docker start compliance-qdrant
```

```powershell
uvicorn src.api.main:app
```

```powershell
streamlit run app/streamlit_app.py
```

2. **Réchauffe les modèles** : pose une fois chaque question de la section 3. Le premier appel
   charge BGE-M3 et Qwen, et c'est lent.
3. **Enregistre le plan B** : une sauvegarde JSON par question de démo, dans `docs/demo_backup/`.

```powershell
New-Item -ItemType Directory -Force docs\demo_backup
```

```powershell
$body = @{question="Compare la loi tunisienne 2004-63 et le RGPD sur le consentement"} | ConvertTo-Json
```

```powershell
Invoke-RestMethod -Uri http://localhost:8000/agent -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 900 | ConvertTo-Json -Depth 8 | Out-File -Encoding utf8 docs\demo_backup\agent_comparatif.json
```

   Fais de même pour les autres questions, en changeant `question` et le nom du fichier. Pour une
   clause, utilise l'URL `/check-clause` et le corps `@{clause="..."}`.

4. Enregistre la sortie MCP :

```powershell
python scripts/mcp_client_demo.py > docs\demo_backup\mcp_demo.txt
```

5. **Optionnel, mais conseillé :** enregistre une courte vidéo de la démo complète (Win + G, la
   barre de jeu Xbox). Si la machine rame le jour J, tu montres la vidéo.

## 2. Le jour J, avant de passer

- Branche le chargeur. Ferme les autres applications (Qwen 7B utilise beaucoup de RAM).
- Lance les 3 terminaux **15 minutes avant**, puis pose une question pour réchauffer les modèles.
- Ouvre dans le navigateur 3 onglets : Streamlit, Swagger (`/docs`) et le dépôt GitHub.
- Garde `docs\demo_backup\` ouvert dans l'explorateur.
- Agrandis la police du terminal (Ctrl + molette) pour la démo MCP.

## 3. Scénario de la démo (5 minutes)

| Temps | Action | Ce qu'il faut dire | Plan B |
|---|---|---|---|
| 0:00 | Streamlit, page Assistant, agent activé. Question : *Quelles sont les bases légales du traitement selon le RGPD ?* | « La réponse cite l'article 6, chaque phrase renvoie à une source [Sx]. » Ouvre « Sources récupérées » | capture `01_chat_simple.png` |
| 1:00 | Question : *Compare la loi tunisienne 2004-63 et le RGPD sur le consentement* | « L'agent détecte deux lois et passe en mode comparatif : une recherche par juridiction. » Ouvre « Étapes de l'agent » | `agent_comparatif.json` |
| 2:00 | Question en arabe : *ما هي شروط معالجة المعطيات الشخصية في القانون التونسي؟* | « BGE-M3 est multilingue : une question arabe retrouve le texte français. C'est aussi notre limite principale. » | `arabe.json` |
| 3:00 | Page Vérification de clause : *Le prestataire peut transférer les données des clients vers tout pays tiers sans les en informer.* | « Verdict NON CONFORME, avec les articles qui le justifient (par exemple l’article 51 de la loi tunisienne sur les transferts). » | `clause.json` |
| 4:00 | Terminal : `python scripts/mcp_client_demo.py` | « Le même moteur est exposé comme serveur MCP : 4 outils, utilisables par n'importe quel client MCP. » | `mcp_demo.txt` |
| 4:45 | Montrer l'avertissement | « Ce n'est pas un avis juridique : c'est un outil d'aide à la recherche. » | |

**Règle d'or :** si une réponse prend plus de 60 secondes, ne reste pas à attendre. Dis « pour
gagner du temps, voici la réponse enregistrée hier avec exactement la même question », et ouvre le
fichier du plan B.

## 4. Plan des diapositives (10 à 12)

| # | Diapositive | Contenu | Qui la présente |
|---|---|---|---|
| 1 | Titre | Compliance Copilot, l'équipe, la date | |
| 2 | Problème | 3 textes, 3 langues, des entreprises tunisiennes qui traitent des données européennes | |
| 3 | Objectifs | les critères du cahier des charges (RAG avec citations, MCP, agent, 50+ questions, baseline contre version améliorée) | |
| 4 | Données | le tableau du corpus (1 605 chunks), le découpage par article, les métadonnées ; pas de texte arabe | |
| 5 | Architecture | le schéma (section 2 du rapport) | |
| 6 | Agent et MCP | les nœuds LangGraph ; les 4 outils MCP | |
| 7 | Méthode d'évaluation | 56 questions (30 ar / 15 fr / 11 en), Recall@k, MRR, RAGAS, citations | |
| 8 | Résultats de la recherche | **figure 1** : baseline contre version améliorée ; le défaut v1 et sa correction | |
| 9 | Résultats de la génération | RAGAS (figure 3) et citations (figure 4), avant/après le validateur strict | |
| 10 | Démo | la démo en direct (section 3) | |
| 11 | Limites | l'arabe, la fidélité qui n'est pas l'exactitude, le quota, le modèle 7B local | |
| 12 | Perspectives et conclusion | texte arabe officiel, fine-tuning, NLI ; message final | |

**Conseils :**
- Une idée par diapositive, avec un chiffre clé en gros (par exemple « −16 points → corrigé »).
- Insère directement les PNG de `docs/figures/`.
- Garde une diapositive de secours qui contient les captures d'écran de la démo.

## 5. Questions probables du jury et réponses

| Question | Réponse courte |
|---|---|
| Pourquoi le dense bat-il l'hybride ? | BM25 fait remonter des chunks qui partagent des mots fréquents du vocabulaire juridique, et il est nul en arabe. La fusion RRF dilue le bon classement du dense. |
| La règle v2 n'est-elle pas sur-ajustée ? | Elle a été choisie après le benchmark, et on le dit. Elle se justifie sans les chiffres : un « article 2 » existe dans les 7 documents. Il faudrait un jeu de test séparé pour la confirmer. |
| Comment garantissez-vous les citations ? | Le contexte est numéroté [S1…Sn]. Le validateur vérifie que chaque [Sx] existe, détecte les affirmations non sourcées et les articles incohérents. Une réponse sans citation reçoit le statut `citation_warning`, et l'agent la régénère une fois. |
| Pourquoi ne pas avoir utilisé GPT-4 ou Claude ? | Confidentialité des données juridiques, et un coût nul : génération locale avec Ollama. Groq sert uniquement à l'évaluation. |
| Pourquoi seulement 3 métriques RAGAS ? | Quota gratuit de 100 requêtes par jour. context_precision coûte 5 appels par question. La qualité de la recherche est déjà mesurée par Recall@k et MRR. |
| Comment l'arabe fonctionne-t-il sans texte arabe ? | BGE-M3 place les langues dans un même espace : une question arabe retrouve le passage français. Mais c'est notre point faible (R@5 de 0.67). |
| Qu'apporte l'agent par rapport au RAG simple ? | Le routage par loi, une recherche par juridiction en mode comparatif (le RAG simple peut ne ramener qu'une seule loi), et la vérification des citations avec une régénération. |
