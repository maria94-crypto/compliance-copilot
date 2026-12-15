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
ollama pull qwen2.5:3b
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

### Recherche (56 questions, 71 chunks pertinents)

| Méthode | Recall@5 | MRR@5 | Recall@10 | MRR@10 |
|---|---|---|---|---|
| Dense seul (baseline) | _à compléter_ | | | |
| Adaptatif BM25/dense/hybride | 0.7432 | 0.6158 | 0.8533 | 0.6303 |

### Génération : RAGAS (juge `openai/gpt-oss-120b`) et citations

_Tableaux à compléter à partir de `data/evaluation/ragas_summary.csv` et `citation_summary.csv`
(global et par langue)._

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
