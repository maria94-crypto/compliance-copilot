# Guide pour terminer le projet Compliance Copilot

Ce guide décrit, dans l'ordre, tout ce qu'il reste à faire pour livrer le projet selon le cahier des
charges : un dépôt GitHub, un rapport technique, une démo et une présentation.

**Comment l'utiliser :**
- Suis les étapes **dans l'ordre**. Chacune indique son objectif, les fichiers concernés, les
  commandes exactes, le résultat attendu, quoi faire en cas de problème, et le critère qui dit
  qu'elle est terminée.
- Lance **une commande à la fois** et lis sa sortie avant de passer à la suivante.
- Coche ta progression dans `docs/CHECKLIST.md`.
- Toutes les commandes se lancent dans **PowerShell**, à la racine du projet, **avec le venv activé** :

```powershell
cd "C:\Users\DELL\Desktop\Projet RAG\compliance-copilot"
venv\Scripts\activate
```

Ton invite doit commencer par `(venv) PS C:\...\compliance-copilot>`.

---

## Vue d'ensemble

| # | Étape | Durée | Appelle Groq ? | Dépend de |
|---|---|---|---|---|
| 1 | Installer les nouveaux fichiers | 15 min | non | — |
| 2 | Lancer tous les tests | 5 min | non | 1 |
| 3 | Benchmark de recherche final (baseline contre version améliorée) | 30 min | non | 1 |
| 4 | Recalculer les statuts de citation (règle stricte) | 5 min | non | 1 |
| 5 | Analyser les 5 questions arabes jamais retrouvées | 30 min | non | 1 |
| 6 | Terminer RAGAS | 1 à 2 jours (quota) | **oui** | — |
| 7 | Tester de bout en bout l'API, l'agent et Streamlit, et faire les captures | 1 h | non (Ollama) | 1, 2 |
| 8 | Générer les figures du rapport | 5 min | non | 3, 6 |
| 9 | Mettre à jour le README | 30 min | non | 3 à 8 |
| 10 | Rédiger le rapport technique | 1 jour | non | 3 à 9 |
| 11 | Préparer la démo et la présentation | ½ jour | non | 7, 10 |
| 12 | Livraison Git finale (tag v1.0) | 15 min | non | tout |

**Calendrier conseillé :**
- **Jour 1** : étapes 1 à 5, et le premier lot RAGAS (étape 6) en arrière-plan.
- **Jour 2** : suite de RAGAS, étape 7 (tests de bout en bout et captures d'écran).
- **Jour 3** : fin de RAGAS, étapes 8 et 9.
- **Jour 4** : étape 10 (rapport).
- **Jour 5** : étapes 11 et 12, puis une répétition de la démo.

L'étape 6 dépend du quota Groq (100 requêtes par jour). Lance-la chaque jour **en premier**, puis
travaille sur les autres étapes pendant qu'elle tourne.

---

## Étape 1 : Installer les nouveaux fichiers

**Objectif :** ajouter au projet les corrections et les scripts préparés.

### 1.1 Les fichiers fournis

| Fichier fourni | Destination dans le projet | Type |
|---|---|---|
| `src/retrieval/adaptive_retriever.py` | `src\retrieval\adaptive_retriever.py` | **remplace** (correction v2 et reranker optionnel) |
| `src/generation/rag_pipeline.py` | `src\generation\rag_pipeline.py` | **remplace** (validateur strict par défaut) |
| `src/generation/strict_citation_validator.py` | `src\generation\` | nouveau |
| `src/services.py` | `src\services.py` | **remplace** (variable `COMPLIANCE_USE_RERANKER`) |
| `scripts/benchmark/evaluate_baseline_vs_improved.py` | `scripts\benchmark\` | déjà copié normalement |
| `scripts/benchmark/recompute_citation_status.py` | `scripts\benchmark\` | nouveau |
| `scripts/benchmark/inspect_failed_questions.py` | `scripts\benchmark\` | nouveau |
| `scripts/report/make_figures.py` | `scripts\report\` | nouveau |
| `tests/test_strict_citation_validator.py` | `tests\` | nouveau |
| `tests/test_adaptive_strategy.py` | `tests\` | nouveau |
| `.env.example` | racine | nouveau (sans aucun secret) |
| `docs/GUIDE_FIN_DE_PROJET.md`, `docs/CHECKLIST.md`, `docs/RAPPORT_TECHNIQUE.md`, `docs/DEMO.md`, `docs/PROJECT_STATUS.md` | `docs\` | nouveaux |

### 1.2 Sauvegarder les fichiers qui vont être remplacés

```powershell
New-Item -ItemType Directory -Force backup_15dec
```

```powershell
Copy-Item src\retrieval\adaptive_retriever.py, src\generation\rag_pipeline.py, src\services.py backup_15dec\
```

`backup_15dec` ne doit pas aller sur GitHub. Ajoute-le au `.gitignore` :

```powershell
Add-Content .gitignore "backup_15dec/"
```

### 1.3 Copier les fichiers

Décompresse l'archive `compliance-copilot-final.zip` dans `Téléchargements`, puis :

```powershell
Expand-Archive "$env:USERPROFILE\Downloads\compliance-copilot-final.zip" -DestinationPath "$env:TEMP\cc-final" -Force
```

```powershell
Copy-Item "$env:TEMP\cc-final\compliance-copilot-final\*" -Destination . -Recurse -Force
```

### 1.4 Vérifier

```powershell
Test-Path src\generation\strict_citation_validator.py, scripts\benchmark\recompute_citation_status.py, scripts\benchmark\inspect_failed_questions.py, scripts\report\make_figures.py, docs\CHECKLIST.md
```

**Résultat attendu :** `True` cinq fois.

**En cas de problème :** si un `False` apparaît, copie ce fichier à la main depuis
`%TEMP%\cc-final\compliance-copilot-final\`.

### 1.5 Installer matplotlib (pour les figures)

```powershell
pip install matplotlib
```

✅ **L'étape est terminée quand** les 5 `Test-Path` affichent `True`.

---

## Étape 2 : Lancer tous les tests

**Objectif :** vérifier que les corrections ne cassent rien.

```powershell
python -m pytest -q
```

**Résultat attendu :** environ 57 tests réussis et aucun échec : les 46 d'avant, plus 11 nouveaux
(5 pour le validateur strict, 6 pour la stratégie adaptative).

**Si `test_rag_pipeline.py` échoue :** ce test construit peut-être un `RAGPipeline` sans validateur,
avec une réponse factice qui ne contient pas `[S1]`. La règle stricte la refuse alors, et c'est
voulu. Corrige le test en ajoutant `[S1]` dans la réponse factice, ou envoie la sortie du test pour
qu'on l'adapte ensemble.

**Si `test_adaptive_strategy.py` échoue à l'import :** vérifie que `adaptive_retriever.py` a bien
été remplacé (il doit contenir `exact_reference_strategy`) :

```powershell
Select-String -Path src\retrieval\adaptive_retriever.py -Pattern "exact_reference_strategy" | Select-Object -First 1
```

Ensuite, commite :

```powershell
git add src tests .env.example .gitignore
```

```powershell
git commit -m "Retrieval adaptatif v2, reranker optionnel et validation stricte des citations"
```

✅ **L'étape est terminée quand** `pytest` affiche `0 failed`.

---

## Étape 3 : Benchmark de recherche final (baseline contre version améliorée)

**Objectif :** produire le tableau « baseline contre version améliorée » demandé par le cahier des
charges, sur les 56 questions.

### 3.1 Lancer le benchmark complet, avec le reranker

Qdrant doit tourner :

```powershell
docker start compliance-qdrant
```

```powershell
python -m scripts.benchmark.evaluate_baseline_vs_improved
```

- La première fois, le script télécharge `bge-reranker-v2-m3` (environ 2 Go).
- Il faut compter 5 à 15 minutes sur le processeur.
- Il produit `data\evaluation\retrieval_final_summary.csv` et `retrieval_final_per_question.csv`.

### 3.2 Décider de la version améliorée

Compare les lignes `dense`, `dense+rerank` et `adaptive_v2` dans le tableau **Top-5**.

| Cas | Décision | Ce qu'il faut faire |
|---|---|---|
| **A.** `dense+rerank` a un MRR@5 **et** un Recall@5 plus élevés que `dense` | La version améliorée est **adaptive v2 + reranker** | Activer le reranker (3.3) |
| **B.** `dense+rerank` améliore seulement le MRR (Recall égal) | Le reranker améliore le **classement** : il reste un gain réel | Activer le reranker (3.3), et noter dans le rapport « gain de classement » |
| **C.** `dense+rerank` ≤ `dense` | La version améliorée est **adaptive v2** (correction de la règle) | Ne pas activer le reranker. Le gain présenté est v1 → v2 (0.646 → 0.807) |

Dans tous les cas, regarde aussi les colonnes **`recall_ar`** : c'est en arabe que le reranker
multilingue a le plus de chances d'aider. Note le résultat par langue pour le rapport.

### 3.3 Activer le reranker (cas A ou B seulement)

Le reranker s'active avec une variable d'environnement, sans toucher au code.

1. Dans le terminal qui lance l'API (et dans celui de la démo MCP), définis la variable **avant**
   de lancer la commande. Le code la lit dans l'environnement du terminal, pas dans `.env` :

```powershell
$env:COMPLIANCE_USE_RERANKER="1"
```

```powershell
uvicorn src.api.main:app
```

2. Note aussi `COMPLIANCE_USE_RERANKER=1` dans `.env.example` et dans le README (section
   « Configuration »), pour que l'équipe sache que la version finale l'utilise.

3. Pour vérifier, pose une question à `/ask` : chaque source doit contenir
   `"adaptive_strategy": "dense+rerank"` (ou `"hybrid+rerank"`).

⚠️ Mesuré sur ton PC : le reranker prend **environ 1 minute par requête** sur le processeur. Pour la démo en direct, laisse-le désactivé, et présente son gain avec le tableau du benchmark.

### 3.4 Commiter les résultats

```powershell
git add data/evaluation/retrieval_final_summary.csv data/evaluation/retrieval_final_per_question.csv scripts/benchmark/evaluate_baseline_vs_improved.py
```

```powershell
git commit -m "Benchmark retrieval final : dense, hybride, adaptatif v1/v2, reranker (56 questions)"
```

✅ **L'étape est terminée quand** tu as choisi la version améliorée (cas A, B ou C) et commité le CSV.

---

## Étape 4 : Recalculer les statuts de citation (règle stricte)

**Objectif :** mesurer l'effet de la correction du validateur sur les 56 réponses déjà générées,
**sans les régénérer et sans appeler le LLM**.

```powershell
python -m scripts.benchmark.recompute_citation_status
```

**Résultat attendu :** un tableau `completed_avant` / `completed_apres` par langue. Le taux
`completed` en arabe doit baisser (de 0.967 à environ 0.80), parce que les réponses sans citation ne
sont plus acceptées. La liste des réponses dont le statut change s'affiche à la fin.

**Fichier produit :** `data\evaluation\citation_status_revalidated.csv`.
`generation_results.jsonl` **n'est pas modifié**.

**Pour le rapport :** recopie le tableau dans la section « Exactitude des citations » et explique
que la règle stricte rend le statut `completed` cohérent entre les langues.

```powershell
git add data/evaluation/citation_status_revalidated.csv
```

```powershell
git commit -m "Evaluation : statuts de citation recalcules avec la regle stricte"
```

✅ **L'étape est terminée quand** le CSV existe et que le tableau est noté.

---

## Étape 5 : Analyser les 5 questions arabes jamais retrouvées

**Objectif :** comprendre pourquoi Q002, Q012, Q037, Q040 et Q042 ne sont retrouvées par aucune
stratégie. Est-ce la question, le qrel ou la recherche ?

```powershell
python -m scripts.benchmark.inspect_failed_questions
```

**Fichier produit :** `data\evaluation\failed_questions_report.md`. Pour chaque question, il donne
la question, la réponse de référence, le ou les passages attendus et le top 5 du dense.

**Ouvre le fichier et remplis la ligne « Diagnostic » de chaque question**, avec l'un de ces trois cas :

| Diagnostic | Comment le reconnaître | Exemple |
|---|---|---|
| **Question ambiguë** | La question ne dit pas de quelle loi il s'agit, et le top 5 contient des articles d'une autre loi qui répondent aussi | « l'article 1 » sans préciser la loi |
| **Qrel incorrect** | Le passage attendu ne répond pas vraiment à la question, alors qu'un passage du top 5 y répond | Une question sur le Comité IA, avec un qrel pointant ailleurs |
| **Échec de la recherche** | Le passage attendu répond bien à la question, mais il n'apparaît pas dans le top 5 | Une formulation arabe trop éloignée du texte français |

**Ne corrige pas les qrels maintenant**, car ça changerait les résultats déjà publiés. Écris le
diagnostic dans le rapport, section « Limites ». Si tu corriges quand même un qrel, sauvegarde
d'abord `qrels_expanded.json`, puis relance l'étape 3.

```powershell
git add data/evaluation/failed_questions_report.md
```

```powershell
git commit -m "Evaluation : analyse des questions jamais retrouvees"
```

✅ **L'étape est terminée quand** les 5 diagnostics sont remplis.

---

## Étape 6 : Terminer RAGAS

**Objectif :** obtenir faithfulness, answer_relevancy et context_recall sur les 56 questions.

**État actuel :** faithfulness 50/56 (0.834), le reste à 0. Limite Groq : 100 requêtes par jour
pour `gpt-oss-120b`.

**Ce qu'il reste à appeler :** faithfulness 6 × 2 = 12, answer_relevancy 56 × 1 = 56,
context_recall 56 × 1 = 56, soit **124 requêtes**.

**Décision :** `context_precision` et `factual_correctness` ne sont **pas** calculées. Elles
demanderaient environ 480 requêtes. Indique-le dans le rapport.

### 6.1 Chaque jour, après un redémarrage du noyau

Dans `notebooks\04_generation_ragas_evaluation.ipynb`, exécute dans l'ordre :
1. `1. IMPORTS ET CONFIGURATION`
2. `2. CHARGEMENT DES QUESTIONS`
3. la cellule qui charge `results` (elle affiche `Statuts : completed 36 / citation_warning 20`)
4. **A0**, puis **A**, puis **B**

### 6.2 Ajouter la cellule « changer de juge » (une seule fois)

Crée une nouvelle cellule **juste après la cellule B** (c'est la cellule B2 de `notebooks/ragas_cellules_a_coller.py`) :

```python
# Changer de juge pour UNE métrique entière (le juge est enregistré dans chaque score)
def set_judge(model):
    global ragas_judge, JUDGE_MODEL
    JUDGE_MODEL = model
    if "gpt-oss" in model:
        extra = {"reasoning_effort": "low"}
    elif "qwen3" in model:
        extra = {"reasoning_format": "hidden"}   # masque le <think>, sinon RAGAS ne lit pas le JSON
    else:
        extra = {}
    llm = ChatGroq(model=model, api_key=os.getenv("GROQ_API_KEY_1"), temperature=0,
                   max_tokens=2048, timeout=180, n=1, **extra)
    ragas_judge = LangchainLLMWrapper(langchain_llm=llm, bypass_n=True)
    for m in metrics:              # RAGAS mémorise le juge dans chaque métrique
        if hasattr(m, "llm"):
            m.llm = ragas_judge
    print("Juge actif :", JUDGE_MODEL)
```

### 6.3 Plan des lancements

**Important :** la cellule B lance `run_ragas_by_metric()` sur **toutes** les métriques. Remplace sa dernière ligne `run_ragas_by_metric()` par un commentaire (`# run_ragas_by_metric()`), puis utilise les lancements ci-dessous.

**Lancement 1** (dès que le quota de `gpt-oss-120b` est revenu) : 6 + 56 = 62 requêtes.

```python
set_judge("openai/gpt-oss-120b")
run_ragas_by_metric(only_metrics=["faithfulness", "context_recall"])
```

**Lancement 2** : `answer_relevancy`. Deux options, choisis-en **une seule** et garde-la pour les 56 questions.
- **Option rapide :** un autre modèle, qui a son propre quota. ⚠️ `llama-3.3-70b-versatile`
  n'existe plus sur Groq (erreur 404). Liste d'abord les modèles disponibles :

```python
from groq import Groq
print(sorted(m.id for m in Groq(api_key=os.getenv("GROQ_API_KEY_1")).models.list().data))
```

  Choisis un grand modèle de la liste, **différent** de `openai/gpt-oss-20b` (le générateur des
  réponses : un modèle ne doit pas se juger lui-même). Teste-le sur une seule question avant de
  lancer les 56.

- **Option homogène :** le même juge le lendemain.

```python
set_judge("openai/gpt-oss-120b")
run_ragas_by_metric(only_metrics=["answer_relevancy"])
```

**Si la cellule affiche « ⛔ Quota Groq atteint »**, c'est normal. Rien n'est perdu. Relance la
même cellule plus tard : elle reprend où elle s'était arrêtée.

**Si des lignes affichent « (erreur : ...) »**, relance seulement ces lignes à la fin :

```python
run_ragas_by_metric(only_metrics=["faithfulness", "context_recall", "answer_relevancy"], retry_errors=True)
```

### 6.4 Agréger

Exécute la cellule **C**. Avant, remplace dans la cellule C le bloc « Avancement par métrique » par
ce code corrigé :

```python
    err = df["error"].notna() if "error" in df.columns else pd.Series(False, index=df.index)
    print("\nAvancement par métrique (scores valides / erreurs) :")
    print(df.assign(err=err).groupby("metric")
            .agg(valides=("score", "count"), erreurs=("err", "sum"))
            .reindex(METRIC_ORDER))
```

**Résultat attendu :** `n = 56` pour faithfulness, answer_relevancy et context_recall.
Fichiers produits : `data\evaluation\ragas_summary.csv` et `ragas_per_question.csv`.

### 6.5 Analyser les scores faibles (pour le rapport)

Nouvelle cellule, après C :

```python
low = wide[(wide.get("faithfulness", 1) < 0.6)].merge(
    pd.DataFrame(results)[["query_id", "question", "answer"]], on="query_id")
for _, r in low.iterrows():
    print(f"\n=== {r.query_id} ({r.language}) faithfulness={r.faithfulness:.2f} ===")
    print("Q :", r.question)
    print("R :", r.answer[:600])
```

Pour 3 à 5 cas, note la cause probable : une affirmation sans source, une réponse générale, un
mauvais passage récupéré…

### 6.6 Commiter

```powershell
git add notebooks data/benchmark/ragas_metric_scores.jsonl data/evaluation/ragas_summary.csv data/evaluation/ragas_per_question.csv
```

```powershell
git commit -m "Evaluation RAGAS : faithfulness, answer_relevancy, context_recall (56 questions)"
```

✅ **L'étape est terminée quand** les 3 métriques ont `n = 56` dans `ragas_summary.csv`.

---

## Étape 7 : Tester de bout en bout l'API, l'agent et Streamlit, et faire les captures

**Objectif :** vérifier que tout fonctionne avec le vrai pipeline, et récupérer des captures pour
le rapport et la démo.

### 7.1 Démarrer les services (3 terminaux, venv activé dans chacun)

| Terminal | Commande |
|---|---|
| 1 : Qdrant + Ollama | `docker start compliance-qdrant`, puis vérifier qu'Ollama tourne (`ollama list`) |
| 2 : API | `uvicorn src.api.main:app` (et `$env:COMPLIANCE_USE_RERANKER="1"` avant, si cas A ou B) |
| 3 : interface | `streamlit run app/streamlit_app.py` |

Attends le message `Application startup complete` dans le terminal 2 avant d'utiliser l'interface.
Le premier appel charge les modèles et peut prendre 1 à 2 minutes.

### 7.2 Tester l'API seule (Swagger)

Ouvre `http://localhost:8000/docs` et teste chaque endpoint avec **Try it out**.

| Endpoint | Corps de la requête | À vérifier |
|---|---|---|
| `POST /ask` | `{"question": "Quelles sont les conditions de licéité du traitement selon le RGPD ?"}` | `status`, `answer` avec des `[Sx]`, `sources` |
| `POST /agent` | `{"question": "Compare la loi 2004-63 et le RGPD sur le consentement"}` | `"mode": "comparative"`, `laws_covered` avec les 2 lois, `agent_trace` |
| `POST /compare` | `{"question": "Droit d'accès de la personne concernée", "laws": ["TN_2004_63", "GDPR"]}` | une section par loi |
| `POST /check-clause` | `{"clause": "Le prestataire peut transférer les données des clients vers tout pays tiers sans les en informer."}` | `verdict` = `NON CONFORME` |

### 7.3 Tester l'interface : 8 scénarios

| # | Page / mode | Saisie | Ce qui est attendu |
|---|---|---|---|
| 1 | Assistant, agent activé | `Quelles sont les bases légales du traitement selon le RGPD ?` | réponse avec citations, article 6 dans les sources |
| 2 | Assistant, agent activé | `Compare la loi tunisienne 2004-63 et le RGPD sur le consentement` | caption « Mode comparatif », les 2 lois couvertes |
| 3 | Assistant, agent activé | `What are the obligations for providers of high-risk AI systems under the AI Act?` | sources AI Act en anglais |
| 4 | Assistant, agent activé | `ما هي شروط معالجة المعطيات الشخصية في القانون التونسي؟` | réponse avec des sources TN en français |
| 5 | Assistant, agent **désactivé** (baseline) | la même question qu'au n°2 | comparer avec la réponse de l'agent |
| 6 | Assistant, filtre Pays = Tunisie | `Quels sont les droits de la personne concernée ?` | uniquement des sources TN_2004_63_FR |
| 7 | Vérification de clause | `Les données de santé des employés seront conservées sans limitation de durée.` | un verdict + des articles cités |
| 8 | Vérification de clause | `Les candidatures sont présélectionnées automatiquement par un système d'IA sans intervention humaine.` | l'AI Act détecté dans les lois de référence |

Pour chaque scénario, déplie « Étapes de l'agent » et « Sources récupérées » avant de faire la
capture.

### 7.4 Faire les captures

Avec **Win + Maj + S**, enregistre au moins ces images dans `docs\screenshots\` :
`01_chat_simple.png`, `02_comparatif.png`, `03_arabe.png`, `04_clause.png`, `05_sources.png`,
`06_swagger.png`, `07_mcp_demo.png` (la console de `mcp_client_demo.py`).

### 7.5 Si quelque chose ne marche pas

| Symptôme | Cause probable | Solution |
|---|---|---|
| « API injoignable » dans Streamlit | l'API n'est pas lancée | terminal 2 : `uvicorn src.api.main:app` |
| Erreur 500 sur `/agent` | Ollama arrêté | lancer Ollama, puis `ollama run qwen2.5:7b "test"` |
| La requête dure plus de 5 minutes | Qwen 7B est lent sur le processeur | attendre ; pour la démo, utiliser les réponses préparées (étape 11) |
| `ValueError: Loi inconnue` | mauvaise valeur dans `laws` | utiliser `TN_2004_63`, `GDPR` ou `EU_AI_ACT` |
| Réponse arabe sans citation | limite du modèle | c'est un cas réel : le statut sera `citation_warning` grâce à la règle stricte |

```powershell
git add docs/screenshots
```

```powershell
git commit -m "Docs : captures d'ecran de l'interface et de la demo MCP"
```

✅ **L'étape est terminée quand** les 8 scénarios ont été testés et les 7 captures enregistrées.

---

## Étape 8 : Générer les figures du rapport

```powershell
python -m scripts.report.make_figures
```

**Résultat attendu :** quatre fichiers dans `docs\figures\`.

| Figure | Contenu |
|---|---|
| `fig1_retrieval_strategies.png` | Recall@5 et MRR@5 pour chaque stratégie |
| `fig2_retrieval_by_language.png` | Recall@5 par langue (dense, reranker, v1) |
| `fig3_ragas_by_language.png` | RAGAS par langue |
| `fig4_citations_by_language.png` | indicateurs de citation par langue |

Si une ligne `· absent : ...` apparaît, le CSV correspondant n'existe pas encore : termine
l'étape 3 ou 6, puis relance le script.

```powershell
git add docs/figures scripts/report
```

```powershell
git commit -m "Docs : figures d'evaluation"
```

✅ **L'étape est terminée quand** les 4 PNG existent.

---

## Étape 9 : Mettre à jour le README

Ouvre `README.md` et remplace la section **Résultats** par les vrais chiffres :

1. **Retrieval** : le tableau Top-5 de `retrieval_final_summary.csv`. Garde les lignes dense,
   adaptive_v1, adaptive_v2, hybrid, bm25, ainsi que dense+rerank si le cas A ou B s'applique.
2. **Génération (RAGAS)** : le tableau de `ragas_summary.csv` (global, ar, en, fr, n).
3. **Citations** : le tableau de la cellule D, plus le tableau avant/après de l'étape 4.
4. Insère la figure 1 : `![Retrieval](docs/figures/fig1_retrieval_strategies.png)`.
5. Dans **Limites**, ajoute : le quota Groq (2 métriques RAGAS non calculées), les 5 questions
   arabes jamais retrouvées et la lenteur du 7B sur processeur.
6. Ajoute un lien vers `docs/RAPPORT_TECHNIQUE.md` et `docs/DEMO.md`.

```powershell
git add README.md
```

```powershell
git commit -m "README : resultats d'evaluation et limites"
```

✅ **L'étape est terminée quand** le README ne contient plus aucun « à compléter ».

---

## Étape 10 : Rédiger le rapport technique

**Fichier :** `docs/RAPPORT_TECHNIQUE.md`, déjà structuré et en partie rempli.

1. Remplis chaque passage marqué **`[À COMPLÉTER]`**. Les chiffres viennent des CSV produits aux
   étapes 3 à 6.
2. Insère les 4 figures et 2 ou 3 captures d'écran.
3. Relis la section **Limites** : elle doit rester honnête (fidélité ≠ exactitude juridique,
   corpus sans texte arabe, règle v2 choisie après le benchmark, quota).
4. Si l'enseignant veut un PDF, ouvre le fichier dans VS Code, puis utilise l'aperçu Markdown et
   l'impression en PDF (extension « Markdown PDF »). Tu peux aussi le copier dans Word.

**Longueur conseillée :** 10 à 15 pages avec les figures.

```powershell
git add docs/RAPPORT_TECHNIQUE.md
```

```powershell
git commit -m "Rapport technique"
```

✅ **L'étape est terminée quand** il ne reste plus aucun `[À COMPLÉTER]` :

```powershell
Select-String -Path docs\RAPPORT_TECHNIQUE.md -Pattern "À COMPLÉTER"
```

Cette commande ne doit rien afficher.

---

## Étape 11 : Préparer la démo et la présentation

**Fichier :** `docs/DEMO.md` (le scénario minute par minute, les questions et le plan B).

1. **La veille :** lance une fois chaque question du scénario pour « réchauffer » les modèles, et
   enregistre les réponses JSON dans `docs/demo_backup/`. C'est le plan B si Ollama est trop lent
   pendant la démo.
2. **Les diapositives** (10 à 12) : suis le plan de la section « Présentation » de `docs/DEMO.md`.
3. **Répète** au moins une fois en conditions réelles, chronomètre en main.

✅ **L'étape est terminée quand** la répétition tient dans le temps imparti et que les sauvegardes
du plan B existent.

---

## Étape 12 : Livraison Git finale

```powershell
python -m pytest -q
```

Vérifie `0 failed`, puis :

```powershell
git status
```

Vérifie que ni `.env`, ni `venv/`, ni `backup_15dec/` n'apparaissent. Ensuite :

```powershell
git add -A
```

```powershell
git commit -m "Version finale du projet"
```

```powershell
git push
```

Crée une version taguée, que l'enseignant peut télécharger telle quelle :

```powershell
git tag -a v1.0 -m "Compliance Copilot - version de rendu"
```

```powershell
git push origin v1.0
```

Pour finir, vérifie sur GitHub :
- La page d'accueil affiche le README avec les résultats et la figure.
- L'onglet **Commits** montre un seul auteur, `maria94-crypto`, et aucun co-auteur.
- Le tag `v1.0` apparaît dans **Releases / Tags**.

✅ **Le projet est livré.**

---

## Annexe A : Commandes utiles

| Action | Commande |
|---|---|
| Activer le venv | `venv\Scripts\activate` |
| Démarrer Qdrant | `docker start compliance-qdrant` |
| Vérifier Qdrant | ouvrir `http://localhost:6333/dashboard` |
| Lister les modèles Ollama | `ollama list` |
| Tests | `python -m pytest -q` |
| Démo MCP | `python scripts/mcp_client_demo.py` (ajouter `--with-llm` pour les outils LLM) |
| API | `uvicorn src.api.main:app` puis `http://localhost:8000/docs` |
| Interface | `streamlit run app/streamlit_app.py` |
| Benchmark de recherche | `python -m scripts.benchmark.evaluate_baseline_vs_improved` |
| Figures | `python -m scripts.report.make_figures` |

## Annexe B : Répartition possible dans une équipe de 4

| Membre | Étapes |
|---|---|
| 1 : Données et ingestion | 5 (questions en échec), section « Données » du rapport |
| 2 : Recherche et benchmark | 3, 4, 6, 8, section « Résultats » du rapport |
| 3 : Agent et MCP | 2, 7.2, démo MCP, section « Architecture » du rapport |
| 4 : Interface, rapport et démo | 7.3 et 7.4, 9, 10 (assemblage), 11 |

## Annexe C : Règles à ne pas oublier

- Ne pas régénérer les 56 réponses (`generation_results.jsonl`).
- Ne jamais supprimer `ragas_metric_scores.jsonl`. Ne pas changer de juge au milieu d'une métrique.
- Ne jamais commiter `.env`. Ne jamais afficher une clé API dans le notebook ou dans une capture.
- Commits sous `maria94-crypto`, sans ligne `Co-Authored-By`.
- Indiquer partout : « Ceci n'est pas un avis juridique. »
