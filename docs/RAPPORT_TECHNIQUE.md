# Compliance Copilot : rapport technique

**Projet de fin de module : AI Engineering**
**Équipe :** [À COMPLÉTER : noms des 4 membres]
**Date :** [À COMPLÉTER]
**Dépôt :** https://github.com/maria94-crypto/compliance-copilot (tag `v1.0`)

> Compliance Copilot est un outil d'aide à la recherche juridique. Ses réponses ne constituent pas
> un avis juridique.

---

## Résumé

Compliance Copilot est un assistant de conformité multilingue (français, anglais, arabe). Il porte
sur trois textes : la loi organique tunisienne 2004-63 sur la protection des données personnelles,
le RGPD et le règlement européen sur l'IA (AI Act).

Le système combine :
- une recherche hybride et adaptative (BGE-M3 dense, BM25, fusion RRF) dans Qdrant ;
- une génération avec citations au niveau de l'article ;
- un agent LangGraph qui route la question, compare les juridictions et vérifie les citations ;
- un serveur MCP qui expose 4 outils ;
- une API FastAPI et une interface Streamlit.

Le système a été évalué sur 56 questions (30 en arabe, 15 en français, 11 en anglais) :
- **Recherche :** le dense BGE-M3 atteint un Recall@5 de 0.807. La première version adaptative
  perdait 16 points à cause d'une règle de routage. Sa correction (v2), suivie d'un
  reranker cross-encoder (bge-reranker-v2-m3), donne un Recall@5 de 0.881 et un MRR@5 de 0.724
  (+23.5 points de Recall@5 par rapport à la v1, +7.5 par rapport au dense seul).
- **Génération :** la fidélité RAGAS est de [À COMPLÉTER : 0.83] et [À COMPLÉTER : x %] des
  réponses citent au moins une source.
- **Limite principale :** l'arabe. Le corpus ne contient aucun texte juridique en arabe.

---

## 1. Contexte et objectifs

### 1.1 Problème
Les entreprises tunisiennes qui traitent des données de résidents européens doivent respecter à la
fois la loi 2004-63 et le RGPD, et bientôt l'AI Act pour leurs systèmes d'IA. Ces textes sont longs,
dans des langues différentes, et leurs notions ne se correspondent pas toujours.

### 1.2 Objectifs (cahier des charges)
- Répondre à des questions juridiques en citant l'article source.
- Comparer deux juridictions sur une même notion.
- Vérifier la conformité d'une clause contractuelle.
- Exposer les fonctions sous forme d'outils MCP (au moins 2, démontrés avec un client).
- Évaluer le système sur au moins 50 questions, en comparant une baseline à une version améliorée.

### 1.3 Utilisateurs visés
[À COMPLÉTER : juriste d'entreprise, DPO, développeur d'un système d'IA… 2 ou 3 lignes]

---

## 2. Architecture

```
Streamlit ──HTTP──► FastAPI : /ask (baseline) · /agent · /compare · /check-clause
                         │
Client MCP ──stdio──► Serveur MCP (4 outils)
                         │
                         ▼   src/services.py : un seul RAGPipeline par processus
Agent LangGraph : route → retrieve → build_context → generate → verify_citations
                  (une régénération si les citations sont invalides) → finalize
                         │
RAGPipeline : AdaptiveRetriever (Qdrant BGE-M3 + BM25 + RRF [+ reranker])
              → ContextBuilder → générateur (Ollama qwen2.5:7b / Groq gpt-oss-20b)
              → StrictCitationValidator → ResponseFormatter (+ avertissement)
```

[À COMPLÉTER : remplacer ce schéma par une figure, par exemple dessinée sur draw.io, puis enregistrée
dans `docs/figures/architecture.png`]

### 2.1 Composants

| Composant | Fichier(s) | Rôle |
|---|---|---|
| Ingestion | `src/ingestion/` | extraction PDF/OCR, nettoyage, découpage par article, métadonnées |
| Index | Qdrant, collection `compliance_legal_chunks` | 1 605 chunks, vecteurs BGE-M3 (1 024 dimensions) |
| Recherche | `src/retrieval/` | dense, BM25, hybride RRF (k = 60), adaptatif, reranker optionnel |
| Contexte | `ContextBuilder` | sources numérotées S1…Sn avec loi, article et pages |
| Génération | `src/generation/` | Ollama `qwen2.5:7b` (local) ou Groq `openai/gpt-oss-20b` |
| Validation des citations | `CitationValidator` + `StrictCitationValidator` | affirmations non sourcées, articles incohérents, au moins une `[Sx]` existante |
| Agent | `src/agent/routing.py`, `src/agent/graph.py` | routage (lois, langue, mode simple ou comparatif), une régénération si les citations sont invalides, trace |
| Vérification de clause | `src/compliance/clause_checker.py` | verdict CONFORME / PARTIELLEMENT CONFORME / NON CONFORME / INDÉTERMINÉ + articles |
| MCP | `src/mcp_server/server.py` | `search_law`, `get_article`, `compare_jurisdictions`, `check_clause_compliance` |
| API | `src/api/main.py` | FastAPI, 4 endpoints |
| Interface | `app/streamlit_app.py` | chat, filtres pays/langue, sources, page clause, trace de l'agent |

### 2.2 L'agent LangGraph
- **route :** détecte les lois citées (mots-clés FR/EN/AR), la langue, et le mode (simple ou
  comparatif).
- **retrieve :** recherche filtrée par loi. En mode comparatif, une recherche par loi.
- **verify_citations :** si les citations sont invalides, une seule régénération, avec une
  consigne plus stricte.
- **finalize :** statut final (`completed`, `citation_warning`, `no_context`, `error`), sources,
  trace et avertissement.

[À COMPLÉTER : capture de la trace de l'agent dans Streamlit]

### 2.3 Serveur MCP
Le serveur expose 4 outils sur le transport stdio (FastMCP, `mcp>=1.10,<2`). Les sorties
`print()` des moteurs sont redirigées vers stderr pour ne pas corrompre le protocole. La démonstration
avec un client (`scripts/mcp_client_demo.py`) appelle les 4 outils (voir `docs/mcp_demo_output.txt`).

### 2.4 Choix techniques justifiés

| Choix | Raison |
|---|---|
| BGE-M3 | modèle multilingue (FR/EN/AR) dans un seul espace d'embeddings, adapté aux questions arabes posées sur des textes français |
| Qdrant | filtres sur les métadonnées (loi, langue, document, statut), Docker local |
| Découpage par article | la citation doit pointer vers un article précis |
| Génération locale avec Ollama | confidentialité, pas de coût ; Groq sert uniquement à l'évaluation |
| Validateur strict | une réponse sans source ne doit jamais être présentée comme fiable |

---

## 3. Données

### 3.1 Corpus

| Document | Langue | Version | Chunks |
|---|---|---|---|
| Loi organique 2004-63 (Tunisie) | FR | originale | 107 |
| RGPD (UE 2016/679) | FR / EN | texte officiel | 229 / 171 |
| AI Act (UE 2024/1689) | FR / EN | originale | 374 / 257 |
| AI Act | FR / EN | consolidée | 269 / 198 |
| **Total** | | | **1 605** |

[À COMPLÉTER : la source de chaque PDF (JORT, EUR-Lex), et les problèmes rencontrés lors de
l'extraction (OCR, en-têtes, notes de bas de page)]

### 3.2 Métadonnées d'un chunk
`law`, `article_number`, `article_title`, `language`, `content_type`, `start_page`, `end_page`,
`chunk_index`, `document_id`, `document_status`.

### 3.3 Benchmark d'évaluation
- **56 questions :** 30 en arabe, 15 en français et 11 en anglais, sur les 3 lois.
- **Qrels :** 71 chunks pertinents, révisés (« qrels étendus ») pour inclure tous les chunks d'un
  article découpé.
- **Réponses de référence :** une par question (`ground_truth`), utilisée par RAGAS.
- **56 réponses générées** une seule fois avec Groq `openai/gpt-oss-20b`, puis figées. Toutes les
  évaluations portent sur ces mêmes réponses.

[À COMPLÉTER : comment les questions ont été écrites, et la répartition par loi]

---

## 4. Méthode d'évaluation

### 4.1 Recherche
- **Métriques :** Recall@k et MRR@k (k = 5 et 10), recherche globale sur tout l'index, sans filtre.
- **Stratégies comparées :** BM25, dense, hybride RRF, adaptatif v1, adaptatif v2, dense + reranker,
  hybride + reranker.
- **Script :** `scripts/benchmark/evaluate_baseline_vs_improved.py`.

### 4.2 Génération
Les trois métriques prioritaires (choix validé avec l'enseignant) sont calculées avec RAGAS 0.4 et
les embeddings BGE-M3 :

| Métrique | Ce qu'elle mesure | Juge |
|---|---|---|
| `faithfulness` | les affirmations de la réponse sont-elles soutenues par les passages récupérés ? | `openai/gpt-oss-120b` (`reasoning_effort="low"`) |
| `answer_relevancy` | la réponse répond-elle à la question ? (strictness = 1) | `qwen/qwen3.8-27b` |
| `answer_correctness` | la réponse est-elle exacte par rapport à la réponse de référence ? (0.75 × F1 factuel + 0.25 × similarité sémantique) | [À COMPLÉTER : juge utilisé] |

- Chaque métrique est calculée avec **un seul juge pour les 56 questions**. Les scores sont
  enregistrés question par question (`ragas_metric_scores.jsonl`), ce qui permet de reprendre après
  un dépassement de quota (100 requêtes par jour et par modèle sur l'offre gratuite de Groq). Les
  juges diffèrent d'une métrique à l'autre : les scores ne se comparent donc pas entre métriques.
- `answer_correctness` pénalise aussi les détails exacts absents d'une référence courte (comptés comme
  faux positifs). Elle tend donc à sous-estimer les réponses détaillées.
- [À COMPLÉTER si calculé : `context_recall`, juge `gpt-oss-120b`.] `context_precision` n'a pas été
  calculée : la qualité de la recherche est déjà mesurée par Recall@k et MRR.

### 4.3 Citations (sans LLM)
Pour chaque réponse, on mesure :
- la présence d'au moins une `[Sx]` ;
- si les `[Sx]` citées existent bien dans les sources ;
- le taux de phrases qui portent une citation ;
- les affirmations non sourcées ;
- les incohérences de numéro d'article.

---

## 5. Résultats

### 5.1 Recherche : baseline contre version améliorée

| Stratégie | R@5 | MRR@5 | R@10 | MRR@10 | R@5 ar | R@5 en | R@5 fr |
|---|---|---|---|---|---|---|---|
| BM25 | 0.250 | 0.170 | 0.286 | 0.175 | 0.000 | 0.455 | 0.600 |
| Hybride RRF | 0.759 | 0.524 | 0.878 | 0.542 | 0.617 | 1.000 | 0.867 |
| Dense BGE-M3 | 0.807 | 0.664 | 0.908 | 0.672 | 0.672 | 1.000 | 0.933 |
| Adaptatif v1 (baseline du pipeline) | 0.646 | 0.500 | 0.783 | 0.514 | 0.672 | 0.636 | 0.600 |
| Adaptatif v2 | 0.807 | 0.661 | 0.908 | 0.669 | 0.672 | 1.000 | 0.933 |
| **Dense + reranker (version améliorée)** | 0.881 | 0.724 | 0.917 | 0.726 | 0.778 | 1.000 | 1.000 |
| Hybride + reranker | 0.890 | 0.706 | 0.908 | 0.709 | 0.794 | 1.000 | 1.000 |

![Figure 1](figures/fig1_retrieval_strategies.png)
![Figure 2](figures/fig2_retrieval_by_language.png)

**Analyse :**
1. **BM25 est inutilisable en arabe** (R@5 = 0) : le corpus ne contient aucun texte arabe, donc aucun
   mot commun. Seul un modèle d'embeddings multilingue peut répondre.
2. **La fusion hybride dégrade le classement** (MRR@5 de 0.52 contre 0.66). BM25 fait remonter des
   chunks qui partagent des mots fréquents du vocabulaire juridique.
3. **Le défaut de l'adaptatif v1 :** la règle « la question cite "article N" → BM25 » s'applique à
   12 questions FR/EN et en dégrade 9. Un « article 2 » existe dans les 7 documents, et BM25 ne peut
   pas savoir lequel est visé. En v2, ces questions passent par le dense, ce qui rattrape 16 points
   de R@5.
4. **Reranker :** le cross-encoder bge-reranker-v2-m3, appliqué aux 20 premiers passages, améliore
   les deux mesures : Recall@5 de 0.807 à 0.881 et MRR@5 de 0.664 à 0.724. Le gain est surtout en
   **arabe** (Recall@5 de 0.672 à 0.778, MRR@5 de 0.539 à 0.639) et en français (Recall@5 de 0.933
   à 1.000). Il rattrape par exemple Q006, Q010 et Q054. Il dégrade une seule question (Q022 :
   0.33 → 0). Combiné à l'hybride, il atteint le meilleur Recall@5 (0.890), mais un MRR plus faible
   (0.706). Contrepartie : environ **1 minute par requête sur CPU** (20 paires question-passage,
   512 tokens).
5. **Version retenue :** adaptatif v2 + reranker. Pour la plupart des questions, l'adaptatif v2
   choisit le dense, et ses résultats sont identiques à ceux du dense seul : la ligne « dense +
   reranker » mesure donc la version améliorée. Elle offre le meilleur MRR et un Recall@5 proche du
   maximum. Le reranker est activé par `COMPLIANCE_USE_RERANKER=1`. Il est désactivé par défaut sur
   CPU à cause de sa latence.

> **Biais à signaler :** la règle v2 a été choisie après avoir vu les résultats du benchmark. Il y a
> donc un risque de sur-ajustement. Le choix se justifie indépendamment des chiffres (les numéros
> d'article sont ambigus), mais un jeu de test séparé serait nécessaire pour le confirmer.

### 5.2 Exactitude des citations

| Métrique | Global | ar | en | fr |
|---|---|---|---|---|
| Réponses avec au moins une `[Sx]` | 71.4 % | 83.3 % | 54.5 % | 60.0 % |
| Citations renvoyant à une source existante | 100 % | 100 % | 100 % | 100 % |
| Phrases avec citation | 18.7 % | 21.0 % | 9.1 % | 21.2 % |
| Incohérences de numéro d'article | 0 | 0 | 0 | 0 |
| `completed`, validateur d'origine | 64.3 % | 96.7 % | 45.5 % | 13.3 % |
| `completed`, validateur strict | [À COMPLÉTER] | | | |

![Figure 4](figures/fig4_citations_by_language.png)

**Analyse :**
- Le validateur d'origine marquait `completed` des réponses arabes sans aucune citation. Le
  validateur strict exige au moins une citation `[Sx]` qui renvoie à une source réelle.
  [À COMPLÉTER : nombre de statuts modifiés, à partir de `citation_status_revalidated.csv`]
- Aucune citation n'est inventée : toutes les `[Sx]` citées existent. En revanche, le taux de
  phrases citées est faible (18.7 %). Les réponses citent souvent une seule fois, en fin de
  paragraphe.

### 5.3 RAGAS

| Métrique | n | Global | ar | en | fr |
|---|---|---|---|---|---|
| Fidélité | [À COMPLÉTER : 56] | [À COMPLÉTER] | | | |
| answer_relevancy | | | | | |
| context_recall | | | | | |

![Figure 3](figures/fig3_ragas_by_language.png)

**Analyse des scores faibles :**

answer_relevancy vaut exactement 0 pour 10 questions (Q007, Q011, Q013, Q017, Q025, Q029, Q035,
Q040, Q042, Q049). Ce ne sont pas des erreurs du juge : ce sont des **refus de répondre**. RAGAS
attribue 0 à toute réponse jugée évasive. Par exemple :
- Q017 : « the sources you provided do not contain Article 2(1) of the GDPR » ;
- Q025 : « Je n'ai pas accès à l'article 3 de la loi organique 2004-63 dans les sources fournies ».

Presque tous ces cas sont des questions qui **citent un numéro d'article** (« selon l'article 1 »,
« article 2(1) », « article 3 »). Ce sont exactement les questions touchées par le défaut de
l'adaptatif v1 (règle « article N → BM25 », section 5.1). Les réponses ont été générées avec ce
pipeline : le bon article n'était pas dans le contexte, et le modèle l'a dit au lieu d'inventer.

Deux conclusions :
1. Le comportement du générateur est **correct** : en l'absence de source, il refuse de répondre au
   lieu d'halluciner. C'est le comportement voulu pour un outil juridique.
2. La cause est **en amont, dans la recherche**, et elle est corrigée en v2 (ces questions passent
   par le dense). Sur ces 10 questions, **8 passent d'un Recall@5 de 0 en v1 à 1.0
   en v2** (Q007, Q011, Q013, Q017, Q025, Q029, Q035, Q049). Les 2 autres (Q040 et Q042, en arabe)
   restent des échecs de la recherche (Q040 : 0.5 avec le reranker). Les 56 réponses n'ont pas été régénérées : les scores de
   génération reflètent donc le pipeline v1 et sous-estiment la version finale.

Moyenne d'answer_relevancy : 0.642 sur les 56 questions, et 0.781 sur les 46 réponses qui ne sont
pas des refus.

Remarque sur le benchmark : Q007 et Q011 posent exactement la même question (objectifs de l'AI Act,
article 1). [À COMPLÉTER : doublon volontaire (variante de formulation) ou à signaler comme limite.]

### 5.4 Évaluation qualitative : agent, MCP et clauses
- `compare_jurisdictions` (consentement, TN contre RGPD) : les deux juridictions sont couvertes,
  avec les bons articles (TN art. 27, RGPD art. 7). Le statut `citation_warning` est justifié par une
  affirmation non sourcée (« consentement électronique »).
- `check_clause_compliance` (transfert vers un pays tiers sans information) : le verdict
  NON CONFORME est correct et TN art. 51 est trouvé. En revanche, la section « points conformes »
  contient un manquement, et le RGPD art. 48 est mal interprété. Ce sont des limites du modèle 7B
  local.
- [À COMPLÉTER : résultats des 8 scénarios de l'interface (étape 7 du guide) ; agent contre
  baseline sur la question comparative]

---

## 6. Limites

1. **Pas de texte arabe dans le corpus.** Les questions arabes sont traitées avec les textes
   français. Le recall arabe (0.672) est le plus faible, et 5 questions arabes ne sont jamais
   retrouvées : [À COMPLÉTER : diagnostic issu de `failed_questions_report.md`].
2. **La fidélité n'est pas l'exactitude juridique.** Une réponse peut être fidèle à un passage qui
   n'est pas le bon.
3. **L'évaluation RAGAS est incomplète.** 2 métriques sur 5 n'ont pas été calculées, à cause du
   quota. Le juge est un LLM, qui peut lui-même se tromper.
4. **Les réponses évaluées viennent de Groq gpt-oss-20b, pas du modèle local.** Le modèle de la démo
   (qwen2.5:7b) est plus faible, comme le montre la vérification de clause.
5. **Performance :** la génération sur processeur prend plusieurs minutes par réponse, et le
   reranker ajoute environ 1 minute par requête sans GPU.
6. **Benchmark :** 56 questions, construites par l'équipe, et une règle v2 choisie après avoir vu
   les résultats.
7. **Couverture juridique :** seulement 3 textes, sans jurisprudence, sans décrets d'application et
   sans délibérations de l'INPDP.

## 7. Perspectives
- Ajouter la traduction arabe officielle de la loi 2004-63 (JORT), puis BM25 arabe.
- Fine-tuner BGE-M3 sur des paires question/article, en arabe en particulier.
- Faire une citation par phrase (génération contrainte) et vérifier chaque affirmation avec un
  modèle NLI.
- Créer un jeu de test séparé pour valider les choix de routage.
- Ajouter les décrets d'application et les délibérations de l'INPDP.

## 8. Organisation de l'équipe

| Membre | Contributions |
|---|---|
| [À COMPLÉTER] | ingestion, corpus |
| [À COMPLÉTER] | recherche, benchmark |
| [À COMPLÉTER] | agent, MCP, API |
| [À COMPLÉTER] | interface, évaluation, rapport |

## 9. Reproduire les résultats

```powershell
docker start compliance-qdrant
python -m pytest -q
python -m scripts.benchmark.evaluate_baseline_vs_improved
python -m scripts.benchmark.recompute_citation_status
python -m scripts.report.make_figures
```

Pour RAGAS, utiliser `notebooks/04_generation_ragas_evaluation.ipynb` (cellules A0, A, B, B2, C, D).

## Annexes
- A. Liste des 56 questions : `data/benchmark/`
- B. Sortie de la démo MCP : `docs/mcp_demo_output.txt`
- C. Analyse des questions en échec : `data/evaluation/failed_questions_report.md`
- D. Captures d'écran : `docs/screenshots/`
