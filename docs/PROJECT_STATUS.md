# Compliance Copilot — Statut du projet

**Dernière mise à jour :** 15 décembre 2026
**Dépôt :** https://github.com/maria94-crypto/compliance-copilot

Ce fichier remplace le statut du 15/12 (matin). Il récapitule ce qui est fait, les résultats mesurés,
les défauts identifiés et les étapes restantes.

---

## 1. Avancement par rapport au cahier des charges

| Exigence | État | Où |
|---|---|---|
| Gestion documentaire (ingestion, découpage par article, métadonnées) | ✅ | `src/ingestion/`, 1 605 chunks dans Qdrant |
| RAG + citations au niveau de l'article | ✅ | `src/retrieval/`, `src/generation/` |
| Serveur MCP, au moins 2 outils démontrés avec un client | ✅ 4/4 | `src/mcp_server/server.py`, `scripts/mcp_client_demo.py`, `docs/mcp_demo_output.txt` |
| Agent LangGraph (routage → recherche par pays → comparaison → vérification des citations) | ✅ | `src/agent/graph.py`, endpoint `POST /agent` |
| Vérification de clause | ✅ | `src/compliance/clause_checker.py`, `POST /check-clause`, outil MCP |
| Interface web (chat, filtres, sources, page clause) | ✅ code / 🟡 à tester avec la vraie API | `app/streamlit_app.py` |
| 50+ questions d'évaluation avec résultats publiés | 🟡 | Retrieval ✅, citations ✅, RAGAS en cours |
| Comparaison baseline vs version améliorée | ✅ | `retrieval_final_summary.csv` : v1 0.646 → reranker 0.881 (R@5) |
| Avertissement « pas un avis juridique » | ✅ | API, MCP, Streamlit |
| README, tests, commits réguliers | ✅ | 46 tests, dont 20 pour l'agent, le MCP et les clauses (avec des composants factices) |
| Rapport technique, démo | ⬜ | |

## 2. Architecture

```
Streamlit ──HTTP──► FastAPI : /ask (baseline) · /agent · /compare · /check-clause
                         │
MCP (stdio) ─────────────┤   src/services.py : un seul RAGPipeline par processus
                         ▼
Agent LangGraph : route → retrieve → build_context → generate → verify_citations
                  (une régénération si les citations sont invalides) → finalize
                         │
RAGPipeline : AdaptiveRetriever (Qdrant BGE-M3 + BM25 + RRF) → ContextBuilder
              → générateur (Ollama qwen2.5:7b / Groq gpt-oss-20b) → CitationValidator
```

- Modèle local par défaut : `qwen2.5:7b`.
- MCP : `mcp>=1.10,<2`, car la version 2 a renommé FastMCP.
- Les sorties `print()` des moteurs sont redirigées vers stderr pour ne pas casser le transport stdio du MCP.

## 3. Résultats

### 3.1 Retrieval : 56 questions (30 ar, 15 fr, 11 en), qrels étendus, recherche globale

Source : `data/evaluation/retrieval_final_summary.csv` (script `evaluate_baseline_vs_improved.py`).

| Stratégie | R@5 | MRR@5 | R@10 | MRR@10 | R@5 ar | R@5 en | R@5 fr |
|---|---|---|---|---|---|---|---|
| **Dense BGE-M3 (baseline)** | **0.807** | **0.664** | **0.908** | **0.672** | 0.672 | 1.000 | 0.933 |
| Adaptive v2 (référence d'article → dense) | 0.807 | 0.661 | 0.908 | 0.669 | 0.672 | 1.000 | 0.933 |
| Hybride RRF | 0.759 | 0.524 | 0.878 | 0.542 | 0.617 | 1.000 | 0.867 |
| Adaptive v1 (**pipeline actuel**) | 0.646 | 0.500 | 0.783 | 0.514 | 0.672 | 0.636 | 0.600 |
| BM25 | 0.250 | 0.170 | 0.286 | 0.175 | 0.000 | 0.455 | 0.600 |
| **Dense + reranker bge-reranker-v2-m3** | 0.881 | 0.724 | 0.917 | 0.726 | 0.778 | 1.000 | 1.000 |
| Hybride + reranker | 0.890 | 0.706 | 0.908 | 0.709 | 0.794 | 1.000 | 1.000 |

**Constats :**
1. Le dense seul est la meilleure stratégie mesurée. La fusion avec BM25 (hybride) dégrade le MRR.
2. L'adaptive v1 perd 16 points de R@5. La règle « la question cite "article N" → BM25 » s'applique
   à 12 questions FR/EN et en dégrade 9. Un « article 2 » existe dans les 7 documents, donc BM25 ne
   peut pas savoir lequel est visé.
3. Avec cette règle remplacée par « → dense » (v2), on retrouve le niveau du dense. Ce choix a été
   fait après avoir vu le benchmark : il faut le signaler. Il se justifie par l'ambiguïté des numéros
   d'article.
4. BM25 = 0 en arabe : le corpus n'a pas de texte arabe. L'arabe est le point faible (R@5 de 0.672).
5. 5 questions arabes ne sont trouvées par aucune stratégie, même dans le top 10 : Q002, Q012, Q037,
   Q040, Q042. Il faut vérifier la question et le qrel.
6. Les anciens chiffres (R@5 0.7432 / MRR@5 0.6158) ne correspondent à aucun fichier de résultats
   actuel. Ils sont remplacés par ce tableau, calculé avec les qrels corrigés.

Ancien benchmark de 15 questions (FR/EN, `evaluate_strategies.py`) : dense R@5 0.956 / MRR 0.872,
adaptative 0.956 / 0.883. Gain non significatif : une seule question (TN05).

### 3.2 Exactitude des citations : 56 réponses sauvegardées (sans appel LLM)

| Métrique | Global | ar | en | fr |
|---|---|---|---|---|
| Réponses avec au moins une citation `[Sx]` | 71.4 % | 83.3 % | 54.5 % | 60.0 % |
| Précision des citations (parmi les réponses qui citent) | 100 % | 100 % | 100 % | 100 % |
| Phrases avec citation | 18.7 % | 21.0 % | 9.1 % | 21.2 % |
| Incohérences de numéro d'article | 0 | 0 | 0 | 0 |
| Statut `completed` | 64.3 % | 96.7 % | 45.5 % | 13.3 % |

**Défaut identifié :** au moins 4 réponses arabes sans aucune citation sont marquées `completed`.
Le `CitationValidator` est plus indulgent en arabe. Correction prévue : une réponse sans `[Sx]`
ne doit jamais être `completed`. On recalculera ensuite les statuts des 56 réponses, sans LLM.

### 3.3 RAGAS (juge Groq `openai/gpt-oss-120b`, `reasoning_effort="low"`)

Fichier : `data/benchmark/ragas_metric_scores.jsonl`, une ligne par question × métrique.

| Métrique | n | Global | ar | en | fr |
|---|---|---|---|---|---|
| Fidélité (faithfulness) | 50/56 | 0.834 | 0.863 | 0.846 | 0.771 |
| answer_relevancy | 0/56 | | | | |
| context_recall | 0/56 | | | | |

- Limite gratuite Groq pour `gpt-oss-120b` : **100 requêtes par jour** (et 200 000 tokens par jour).
  Coût par question : fidélité 2 appels, answer_relevancy 1, context_recall 1, context_precision 5,
  factual_correctness 3 à 4.
- Décision : on calcule seulement la fidélité, answer_relevancy et context_recall (environ 124 appels).
  `context_precision` et `factual_correctness` ne sont pas calculées : trop coûteuses avec le quota
  gratuit, et la qualité de la recherche est déjà mesurée par Recall@k et MRR.
- Chaque métrique doit être calculée avec un seul juge pour les 56 questions (fonction
  `set_judge(...)` dans le notebook).
- Le pilote (3 questions) utilisait `strictness=3` et le raisonnement par défaut : il n'est pas
  directement comparable.
- Bug corrigé : l'ancienne `evaluate_one_question` ignorait la colonne `factual_correctness(mode=f1)`.
- Une fidélité élevée ne veut pas dire que la réponse est juridiquement exacte (surtout en arabe,
  où la recherche est plus faible).

### 3.4 Démo MCP avec LLM (qualitatif, `docs/mcp_demo_output.txt`)

- `compare_jurisdictions` (consentement, TN vs RGPD) : les deux juridictions sont couvertes, avec
  les bons articles (TN art. 27, RGPD art. 7). Statut `citation_warning` justifié : la réponse
  affirme sans source que le consentement « peut être électronique » en UE.
- `check_clause_compliance` (transfert vers un pays tiers sans information) : verdict
  **NON CONFORME** correct, TN art. 51 trouvé. Défauts : la section « points conformes » contient
  un manquement, et le RGPD art. 48 est mal interprété. Ce sont des limites du générateur 7B local.

## 4. Défauts connus et corrections prévues (phase B)

| # | Défaut | Preuve | Correction | État |
|---|---|---|---|---|
| 1 | Règle adaptive « article N → BM25 » | −16 pts de R@5 (0.646 contre 0.807) | `adaptive_retriever.py` : référence d'article → dense, reranker optionnel (`COMPLIANCE_USE_RERANKER=1`) | ✅ code prêt (tests `test_adaptive_strategy.py`) |
| 2 | Réponses sans citation marquées `completed` (arabe) | cellule D + diagnostic | `StrictCitationValidator` (enveloppe le validateur existant) : au moins une `[Sx]` existante obligatoire | ✅ code prêt ; statuts recalculés par `recompute_citation_status.py` |
| 3 | 5 questions arabes jamais retrouvées | benchmark final | `inspect_failed_questions.py` → `failed_questions_report.md` | à analyser |
| 4 | `test_ollama_generator` attendait `qwen2.5:3b` | pytest | test aligné sur `qwen2.5:7b` | ✅ |

Les 56 réponses générées ne sont **pas** régénérées : elles avaient été produites avec un filtre de
document, ce qui limite l'effet du défaut n°1.

## 5. Prochaines étapes

Le détail pas à pas est dans `docs/GUIDE_FIN_DE_PROJET.md`, et la liste à cocher dans `docs/CHECKLIST.md`.

1. ✅ Benchmark avec reranker : version améliorée = adaptatif v2 + reranker (R@5 0.881, MRR@5 0.724).
2. Corriger les défauts 1 et 2, relancer les tests, puis le benchmark retrieval (sans LLM).
3. Finir RAGAS : 6 fidélités, answer_relevancy, context_recall. Puis la cellule C.
4. Tester Streamlit avec la vraie API et faire des captures d'écran.
5. Remplir les tableaux du README.
6. Rédiger le rapport technique (architecture, données, résultats, limites) et la démo.

## 6. Reprendre le travail

```powershell
cd "C:\Users\DELL\Desktop\Projet RAG\compliance-copilot"
venv\Scripts\activate
docker start compliance-qdrant
python -m pytest -q
python scripts/mcp_client_demo.py              # démo MCP sans LLM
uvicorn src.api.main:app                        # API
streamlit run app/streamlit_app.py              # interface
python -m scripts.benchmark.evaluate_baseline_vs_improved --no-rerank
```

Notebook RAGAS : `notebooks/04_generation_ragas_evaluation.ipynb`. Après un redémarrage du noyau,
exécuter les cellules 1 et 2 et le chargement de `results`, puis A0, A, B, et la cellule de lancement.
La cellule de lancement reprend où elle s'était arrêtée.

## 7. Règles

- Ne pas régénérer les 56 réponses. Ne jamais supprimer `ragas_metric_scores.jsonl`.
- Ne pas relancer le juge quand le quota est atteint. Ne pas changer de juge au milieu d'une métrique.
- Ne jamais commiter `.env` ni `venv/`. Commits sous `maria94-crypto`, sans co-auteur.
