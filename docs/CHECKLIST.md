# Checklist de fin de projet : Compliance Copilot

Coche chaque case (`[ ]` → `[x]`) au fur et à mesure. Le détail de chaque ligne est dans
`docs/GUIDE_FIN_DE_PROJET.md` (le numéro d'étape est entre parenthèses).

## A. Installation des corrections (étape 1)
- [ ] Sauvegarde des 3 fichiers remplacés dans `backup_15dec/`
- [ ] `backup_15dec/` ajouté au `.gitignore`
- [ ] Nouveaux fichiers copiés (5 × `True` avec `Test-Path`)
- [ ] `pip install matplotlib`

## B. Tests (étape 2)
- [ ] `test_ollama_generator` attend `qwen2.5:7b`
- [ ] `python -m pytest -q` → **0 failed** (environ 57 tests)
- [ ] Commit « Retrieval adaptatif v2, reranker optionnel et validation stricte des citations »

## C. Retrieval : baseline contre version améliorée (étape 3)
- [ ] Benchmark complet avec reranker terminé
- [ ] Tableau Top-5 et Top-10 recopié (7 stratégies)
- [ ] Décision notée : cas A / B / C → version améliorée = ____________________
- [ ] Si A ou B : `COMPLIANCE_USE_RERANKER=1` testé sur `/ask` (`adaptive_strategy` contient `+rerank`)
- [ ] Résultats par langue notés (surtout l'arabe)
- [ ] CSV commités

## D. Citations (étape 4)
- [ ] `recompute_citation_status` lancé
- [ ] Tableau avant/après par langue noté
- [ ] `citation_status_revalidated.csv` commité

## E. Questions en échec (étape 5)
- [ ] `inspect_failed_questions` lancé
- [ ] Diagnostic rempli pour Q002, Q012, Q037, Q040 et Q042 (ambiguë / qrel / recherche)
- [ ] Rapport commité

## F. RAGAS (étape 6)
- [ ] Cellule B2 `set_judge` ajoutée au notebook
- [ ] Dernière ligne de la cellule B mise en commentaire
- [ ] Fidélité : 56/56
- [ ] context_recall : 56/56
- [ ] answer_relevancy : 56/56 (un seul juge : ____________________)
- [ ] Cellule C corrigée (colonne « erreurs »), exécutée → `n = 56` pour les 3 métriques
- [ ] 3 à 5 scores faibles analysés (cause notée)
- [ ] Notebook et CSV commités (sans aucune clé visible dans les sorties)

## G. Tests de bout en bout et interface (étape 7)
- [ ] `/ask` OK dans Swagger
- [ ] `/agent` OK (mode comparatif, 2 lois couvertes)
- [ ] `/compare` OK
- [ ] `/check-clause` OK (verdict affiché)
- [ ] Streamlit : les 8 scénarios testés
- [ ] Captures : chat, comparatif, arabe, clause, sources, Swagger, démo MCP
- [ ] Captures commitées dans `docs/screenshots/`

## H. Figures et README (étapes 8 et 9)
- [ ] 4 figures générées dans `docs/figures/`
- [ ] README : tableau retrieval
- [ ] README : tableau RAGAS
- [ ] README : tableau citations
- [ ] README : figure, limites, liens vers le rapport et la démo
- [ ] README : avertissement « pas un avis juridique » présent (ligne 7)

## I. Rapport technique (étape 10)
- [ ] Architecture
- [ ] Données
- [ ] Méthode
- [ ] Résultats
- [ ] Limites
- [ ] Perspectives
- [ ] Figures et captures insérées
- [ ] Plus aucun `[À COMPLÉTER]`
- [ ] Relu par un autre membre de l'équipe
- [ ] Export PDF si demandé

## J. Démo et présentation (étape 11)
- [ ] Questions de démo testées la veille
- [ ] Sauvegardes JSON du plan B dans `docs/demo_backup/`
- [ ] Diapositives (10 à 12) prêtes
- [ ] Répétition chronométrée faite
- [ ] Rôle de chaque membre de l'équipe défini

## K. Livraison Git (étape 12)
- [ ] `pytest` → 0 failed
- [ ] `git status` : pas de `.env`, ni de `venv/`, ni de `backup_15dec/`
- [ ] Push sur `main`
- [ ] Tag `v1.0` poussé
- [ ] Sur GitHub : un seul auteur `maria94-crypto`, aucun co-auteur

---

## Vérification finale contre le cahier des charges

| Critère du cahier des charges | Preuve à montrer | OK |
|---|---|---|
| Ingestion et découpage par article, avec métadonnées | `src/ingestion/`, 1 605 chunks Qdrant | [ ] |
| RAG avec citations au niveau de l'article | réponse `/ask` avec des `[Sx]` et l'article | [ ] |
| Au moins 2 outils MCP démontrés avec un client | `scripts/mcp_client_demo.py`, `docs/mcp_demo_output.txt` (4 outils) | [ ] |
| Agent LangGraph | `src/agent/graph.py`, `/agent`, trace dans l'interface | [ ] |
| Vérification de clause | page Streamlit, `/check-clause`, outil MCP | [ ] |
| Interface : chat, filtres pays/langue, sources, page clause | captures 01 à 05 | [ ] |
| 50+ questions d'évaluation avec résultats publiés | 56 questions, CSV dans `data/evaluation/`, README | [ ] |
| Baseline contre version améliorée | `retrieval_final_summary.csv`, figure 1, rapport | [ ] |
| Fidélité et exactitude des citations | RAGAS + tableau des citations | [ ] |
| Toute réponse cite ses sources | validateur strict, sinon `citation_warning` | [ ] |
| Avertissement « pas un avis juridique » | API, MCP, interface, README | [ ] |
| Python, LangChain/LangGraph, Qdrant, FastAPI, Streamlit | `requirements.txt` | [ ] |
| README, tests de base, commits réguliers | README, `tests/`, historique Git | [ ] |
| Rapport technique (architecture, données, résultats, limites) | `docs/RAPPORT_TECHNIQUE.md` | [ ] |
| Démo et présentation | `docs/DEMO.md` + diapositives | [ ] |
| (Optionnel) reranker ou fine-tuning | `dense+rerank` dans le benchmark | [ ] |

## Règles (à relire avant chaque commit)
- [ ] Aucune régénération des 56 réponses
- [ ] `ragas_metric_scores.jsonl` jamais supprimé
- [ ] Pas d'appel Groq quand le quota est atteint, et pas de changement de clé pour contourner le quota
- [ ] Aucune clé API dans le code, le notebook, les captures ou les commits
- [ ] Commits sous `maria94-crypto`, sans `Co-Authored-By`
