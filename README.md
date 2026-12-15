# ⚖️ Compliance Copilot (Tunisie ↔ UE)

Assistant RAG agentique multilingue (français, anglais, arabe) pour les questions de protection des
données et de régulation de l'IA. Il compare la **loi organique tunisienne 2004-63**, le **RGPD** et
l'**AI Act** et cite l'article source de chaque affirmation.

> ⚠️ Outil d'aide à la recherche juridique : ses réponses **ne constituent pas un avis juridique**.

## Fonctionnalités

| Exigence | Implémentation |
|---|---|
| Gestion documentaire | Extraction PDF/OCR, nettoyage, découpage par article, métadonnées (pays, loi, article, version, langue) : `src/ingestion/` |
| RAG + citations | Qdrant + BGE-M3 (dense), BM25, fusion RRF, recherche adaptative, citations `[S1]` validées par `CitationValidator` |
| MCP | Serveur `src/mcp_server/server.py` : `search_law`, `get_article`, `compare_jurisdictions`, `check_clause_compliance` |
| LangGraph | Agent `src/agent/graph.py` : routage → recherche par juridiction → génération → vérification des citations (→ régénération) |
| Benchmark | 56 questions (30 ar, 15 fr, 11 en) : Recall@k, MRR, RAGAS (fidélité…), exactitude des citations |
| Interface web | Streamlit : chat, filtres (pays, loi, langue, version), sources, page de vérification de clause |

## Architecture

```
Question ─► Agent LangGraph
             ├─ route            (langue, lois citées, simple / comparatif)
             ├─ retrieve         (AdaptiveRetriever : BM25 | dense | hybride RRF ;
             │                    multi_law_search équilibré par juridiction)
             ├─ build_context    (ContextBuilder, sources S1…Sn)
             ├─ generate         (Ollama Qwen 2.5 / Groq)
             ├─ verify_citations (CitationValidator) ── invalide ? ─► generate (1 retry)
             └─ finalize         (ResponseFormatter + avertissement)
```

Corpus indexé : 1 605 chunks dans la collection Qdrant `compliance_legal_chunks`.

| Document | Chunks |
|---|---|
| TN_2004_63_FR | 107 |
| EU_GDPR_FR / EN | 229 / 171 |
| EU_AI_ACT_FR / EN (original) | 374 / 257 |
| EU_AI_ACT_FR / EN_CURRENT (consolidé) | 269 / 198 |

Limite connue : le corpus ne contient pas de version arabe des lois. Une question en arabe est traitée
avec les textes en français.

## Installation

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
docker run -d --name compliance-qdrant -p 6333:6333 qdrant/qdrant
ollama pull qwen2.5:7b
```

Créer un fichier `.env` (jamais commité) contenant `GROQ_API_KEY_1=...` si vous utilisez Groq.

## Utilisation

```powershell
uvicorn src.api.main:app --reload          # API : http://localhost:8000/docs
streamlit run app/streamlit_app.py         # Interface : http://localhost:8501
python -m src.mcp_server.server            # Serveur MCP (stdio)
python scripts/mcp_client_demo.py          # Démo client MCP (--with-llm pour les outils LLM)
python -m pytest -q                        # Tests
```

### Endpoints

| Endpoint | Rôle |
|---|---|
| `POST /ask` | RAG de base (baseline) |
| `POST /agent` | Agent LangGraph (routage, comparaison, vérification des citations) |
| `POST /compare` | Comparaison multi-juridiction |
| `POST /check-clause` | Vérification de conformité d'une clause (verdict + articles) |

## Résultats

### Recherche (56 questions : 30 ar, 15 fr, 11 en ; 71 chunks pertinents)

Source : `data/evaluation/retrieval_final_summary.csv`
(`python -m scripts.benchmark.evaluate_baseline_vs_improved`).

| Stratégie | Recall@5 | MRR@5 | Recall@10 | MRR@10 | R@5 ar | R@5 en | R@5 fr |
|---|---|---|---|---|---|---|---|
| Dense BGE-M3 (baseline) | 0.807 | 0.664 | 0.908 | 0.672 | 0.672 | 1.000 | 0.933 |
| Adaptatif v1 (« article N » → BM25) | 0.646 | 0.500 | 0.783 | 0.514 | 0.672 | 0.636 | 0.600 |
| **Adaptatif v2 (« article N » → dense)** | 0.807 | 0.661 | 0.908 | 0.669 | 0.672 | 1.000 | 0.933 |
| Hybride RRF (dense + BM25) | 0.759 | 0.524 | 0.878 | 0.542 | 0.617 | 1.000 | 0.867 |
| BM25 | 0.250 | 0.170 | 0.286 | 0.175 | 0.000 | 0.455 | 0.600 |
| **Dense + reranker bge-reranker-v2-m3 (version améliorée)** | 0.881 | 0.724 | 0.917 | 0.726 | 0.778 | 1.000 | 1.000 |
| Hybride + reranker | 0.890 | 0.706 | 0.908 | 0.709 | 0.794 | 1.000 | 1.000 |

![Retrieval](docs/figures/fig1_retrieval_strategies.png)

### Exactitude des citations (56 réponses sauvegardées, sans appel LLM)

| Métrique | Global | ar | en | fr |
|---|---|---|---|---|
| Réponses avec au moins une citation `[Sx]` | 71.4 % | 83.3 % | 54.5 % | 60.0 % |
| Citations qui renvoient à une source existante | 100 % | 100 % | 100 % | 100 % |
| Phrases avec citation | 18.7 % | 21.0 % | 9.1 % | 21.2 % |
| Statut `completed` (validateur d'origine) | 64.3 % | 96.7 % | 45.5 % | 13.3 % |
| Statut `completed` (validateur strict) | 55.4 % | 83.3 % | 36.4 % | 13.3 % |

### Génération : RAGAS (juge Groq `openai/gpt-oss-120b`)

| Métrique | n | Global | ar | en | fr |
|---|---|---|---|---|---|
| Fidélité (faithfulness) | 50/56 | 0.834 | 0.863 | 0.846 | 0.771 |
| answer_relevancy | _à compléter_ | | | | |
| context_recall | _à compléter_ | | | | |

`context_precision` et `factual_correctness` n'ont pas été calculées (quota gratuit Groq de
100 requêtes par jour) ; la qualité de la recherche est mesurée par Recall@k et MRR.


## Configuration

| Variable | Rôle |
|---|---|
| `GROQ_API_KEY_1` | clé Groq (évaluation et générateur Groq), dans `.env`, jamais commitée |
| `COMPLIANCE_GENERATOR` | `ollama` (défaut, local, lent sur CPU) ou `groq` (rapide, modèle `COMPLIANCE_GROQ_MODEL`, défaut `openai/gpt-oss-20b`) |
| `COMPLIANCE_OLLAMA_MODEL` | modèle Ollama (défaut du générateur : `qwen2.5:7b`) |
| `COMPLIANCE_USE_RERANKER` | `1` pour activer le reranker bge-reranker-v2-m3 dans l'API et le MCP (défaut `0`) |

## Structure

```
src/ingestion/    extraction, nettoyage, découpage, validation du corpus
src/retrieval/    moteurs dense / BM25 / hybride / adaptatif, filtres par loi
src/generation/   pipeline RAG, contexte, générateurs, validation des citations
src/agent/        routage et graphe LangGraph
src/compliance/   vérification de clauses
src/mcp_server/   serveur MCP
src/api/          API FastAPI
app/              interface Streamlit
notebooks/        évaluation RAGAS
data/benchmark/   questions, réponses générées, scores
tests/            tests unitaires (avec composants factices, sans Qdrant ni LLM)
```

## Limites

- Pas de texte juridique arabe dans le corpus, donc les métriques des questions arabes sont à interpréter avec prudence.
- La génération locale sur CPU est lente (Qwen 7B peut dépasser le délai).
- Un score de fidélité élevé ne garantit pas l'exactitude juridique.
- Le reranker coûte environ 1 minute par requête sur CPU (20 passages) : il est désactivé par défaut (`COMPLIANCE_USE_RERANKER=0`) et activable sur une machine avec GPU.
- Q002, Q037 et Q042 (arabe) ne sont retrouvées par aucune stratégie, même avec le reranker.
- La règle v2 de l'adaptatif a été choisie après le benchmark (risque de sur-ajustement, justifié
  par l'ambiguïté des numéros d'article entre documents).
