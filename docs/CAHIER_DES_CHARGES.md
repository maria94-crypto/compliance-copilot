<div align="center">

<sub>PROJET DE FIN DE MODULE · AI ENGINEERING</sub>

# Cahier des charges
## Compliance Copilot

*Assistant de conformité juridique multilingue pour la protection des données et la réglementation de l'IA*

</div>

| | |
|---|---|
| **Intitulé** | Compliance Copilot : assistant juridique fondé sur un RAG agentique |
| **Textes couverts** | Loi organique tunisienne n° 2004-63 · RGPD (UE 2016/679) · AI Act (UE 2024/1689) |
| **Langues** | Français · Anglais · Arabe |
| **Équipe** | Mariem BAALOUCH · Nawres BEN MUSTAPHA · Arij SALLAMI · Ismahen ARAB |
| **Document** | Version 1.0 · Année universitaire 2026–2027 |

> **Portée du document.** Ce cahier des charges fixe l'idée initiale du projet, son périmètre, les
> besoins à satisfaire et les critères selon lesquels le résultat sera jugé. Il ne décrit pas le
> détail de l'implémentation.

---

## TITRE I — Présentation du projet

#### Article 1 · Objet

Le projet consiste à concevoir un assistant qui répond à des questions de conformité sur la protection
des données personnelles et l'intelligence artificielle. Chaque réponse doit s'appuyer sur les textes
officiels et citer l'article dont elle est tirée.

#### Article 2 · Contexte

Une entreprise tunisienne qui traite des données de résidents européens relève à la fois de la loi
organique 2004-63 et du RGPD. Si elle développe ou utilise un système d'IA, l'AI Act s'ajoute. Ces
textes sont volumineux, rédigés dans des langues différentes, et leurs notions ne se recouvrent pas
exactement.

Les assistants conversationnels généralistes répondent de mémoire : ils ne citent pas leurs sources et
peuvent inventer un numéro d'article. En matière juridique, une réponse invérifiable est inutilisable.

#### Article 3 · Idée directrice

> ***Retrouver d'abord, répondre ensuite, citer toujours.***
>
> Le système recherche les passages pertinents dans les textes, rédige sa réponse à partir de ces seuls
> passages et cite chaque affirmation. S'il ne trouve pas de source, il le dit.

#### Article 4 · Objectifs

| | Objectif |
|---|---|
| **O1** | Répondre à une question juridique en français, en anglais ou en arabe, en citant les articles |
| **O2** | Comparer deux juridictions (Tunisie et Union européenne) sur une même notion |
| **O3** | Évaluer la conformité d'une clause contractuelle et donner un verdict motivé |
| **O4** | Rendre ces fonctions accessibles à d'autres applications et à d'autres agents |
| **O5** | Mesurer objectivement la qualité du système et démontrer une amélioration |

#### Article 5 · Périmètre

| Inclus | Exclu |
|---|---|
| Loi 2004-63, RGPD, AI Act (versions originale et consolidée) | Jurisprudence, décrets d'application, délibérations de l'INPDP |
| Questions en français, anglais et arabe | Conseil juridique personnalisé |
| Comparaison Tunisie / UE | Rédaction automatique de contrats |
| Analyse de clauses contractuelles | Mise en production et gestion des utilisateurs |
| Interface web et API | |

---

## TITRE II — Expression des besoins

#### Article 6 · Utilisateurs visés

| Profil | Besoin principal |
|---|---|
| Juriste d'entreprise | Retrouver rapidement l'article applicable et sa formulation exacte |
| Délégué à la protection des données | Comparer les obligations tunisiennes et européennes |
| Équipe produit ou IA | Vérifier une clause ou une pratique avant de la mettre en œuvre |

#### Article 7 · Besoins fonctionnels

*Le système devra…*

| Réf. | Besoin | Priorité |
|---|---|:---:|
| `BF-01` | répondre à une question en citant les articles sources | **Essentiel** |
| `BF-02` | accepter des questions en français, en anglais et en arabe | **Essentiel** |
| `BF-03` | permettre de filtrer par juridiction, texte, langue et version | **Essentiel** |
| `BF-04` | comparer deux juridictions sur une même notion | **Essentiel** |
| `BF-05` | rendre un verdict de conformité sur une clause, avec les articles en cause | **Essentiel** |
| `BF-06` | exposer ses fonctions sous forme d'outils MCP (au moins deux) | **Essentiel** |
| `BF-07` | afficher les passages récupérés pour que l'utilisateur puisse les vérifier | **Essentiel** |
| `BF-08` | signaler une réponse dont les citations sont absentes ou douteuses | Souhaité |
| `BF-09` | montrer les étapes suivies par l'agent pour produire la réponse | Souhaité |

#### Article 8 · Exigences de qualité

| Exigence | Attendu |
|---|---|
| **Fiabilité** | Aucune citation inventée ; sans source, le système le dit au lieu de répondre |
| **Confidentialité** | Pouvoir fonctionner entièrement en local, sans envoyer les clauses analysées à un service externe |
| **Traçabilité** | Chaque réponse indique la loi, l'article, la langue et les pages de ses sources |
| **Transparence** | Un avertissement rappelle que l'outil ne remplace pas un avis juridique |
| **Reproductibilité** | Installation documentée, tests automatisés, évaluation rejouable |

---

## TITRE III — Solution envisagée

#### Article 9 · Principe de fonctionnement

```mermaid
flowchart LR
    Q["Question<br/><small>FR · EN · AR + filtres</small>"] --> R["Recherche<br/><small>passages pertinents</small>"]
    R --> C["Contexte<br/><small>sources numérotées</small>"]
    C --> G["Génération<br/><small>guidée par les sources</small>"]
    G --> V{"Citations<br/>valides ?"}
    V -- oui --> A["Réponse citée"]
    V -- non --> G
```

Un agent orchestre ces étapes. Il identifie les lois visées par la question, choisit entre une réponse
simple et une comparaison, et relance la génération si les citations ne sont pas valides.

#### Article 10 · Orientations techniques

| Domaine | Choix envisagé |
|---|---|
| Recherche | Base vectorielle Qdrant, embeddings multilingues BGE-M3, recherche lexicale BM25 |
| Génération | Modèle exécuté en local (Ollama) ; modèle distant possible pour l'évaluation |
| Orchestration | Agent LangGraph |
| Interopérabilité | Serveur MCP et API REST FastAPI |
| Interface | Application web Streamlit |
| Évaluation | Recherche : Recall@k et MRR · Génération : RAGAS |

#### Article 11 · Données

Le corpus est constitué des textes officiels au format PDF :

- la loi 2004-63, en français ;
- le RGPD, en français et en anglais ;
- l'AI Act, en français et en anglais, dans ses versions originale et consolidée.

Les textes sont découpés par article, pour que chaque citation pointe vers une disposition précise.

> **Point d'attention.** Aucun des textes retenus n'est disponible en arabe dans le corpus. Les
> questions posées en arabe devront être rapprochées de textes français ou anglais, ce qui suppose un
> modèle de recherche multilingue.

---

## TITRE IV — Organisation

#### Article 12 · Équipe

| Membre |
|---|
| Mariem **BAALOUCH** |
| Nawres **BEN MUSTAPHA** |
| Arij **SALLAMI** |
| Ismahen **ARAB** |

Les travaux sont répartis par lots, avec un responsable par lot. Les choix d'architecture sont validés
en commun.

#### Article 13 · Découpage en phases

```mermaid
flowchart LR
    P1["Phase 1<br/>Cadrage"] --> P2["Phase 2<br/>Corpus et ingestion"]
    P2 --> P3["Phase 3<br/>Recherche et génération"]
    P3 --> P4["Phase 4<br/>Agent, MCP et interface"]
    P4 --> P5["Phase 5<br/>Évaluation"]
```

#### Article 14 · Livrables

| | Livrable |
|---|---|
| **L1** | Code source versionné sur GitHub, avec tests automatisés |
| **L2** | Index des textes juridiques et scripts d'ingestion |
| **L3** | API, serveur MCP et démonstration avec un client MCP |
| **L4** | Interface web de démonstration |
| **L5** | Jeu d'évaluation et résultats chiffrés |
| **L6** | Présentation et démonstration lors de la soutenance |

---

## TITRE V — Conditions de réception

#### Article 15 · Critères d'acceptation

| Critère | Seuil |
|---|---|
| Taille du jeu d'évaluation (questions avec réponses de référence) | au moins 50 questions |
| Couverture linguistique du jeu d'évaluation | FR, EN et AR |
| Comparaison d'une version de référence et d'une version améliorée | obligatoire |
| Amélioration par reranker ou par fine-tuning | au moins une |
| Outils MCP démontrés avec un client | au moins 2 |
| Citations renvoyant à une source réellement récupérée | 100 % |
| Métriques de génération mesurées | fidélité, pertinence, exactitude |

#### Article 16 · Risques identifiés

| Risque | Mesure prévue |
|---|---|
| Absence de texte arabe | Recherche multilingue par embeddings plutôt que lexicale |
| Lenteur du modèle local sur CPU | Possibilité de basculer vers un modèle distant pour la démonstration |
| Quotas des API d'évaluation | Résultats enregistrés question par question, avec reprise possible |
| Réponse non sourcée | Validation automatique des citations et avertissement visible |
| Qualité d'extraction des PDF | Contrôle de la qualité du texte après extraction |

---

<div align="center">
<sub>Compliance Copilot · Cahier des charges · Version 1.0</sub>
</div>
