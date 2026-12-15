"""Génère les figures du rapport (PNG) à partir des CSV d'évaluation. Aucun appel LLM.

Usage : python -m scripts.report.make_figures
Entrées (si présentes) :
  data/evaluation/retrieval_final_summary.csv   (evaluate_baseline_vs_improved)
  data/evaluation/ragas_summary.csv             (notebook, cellule C)
  data/evaluation/citation_summary.csv          (notebook, cellule D)
Sorties : docs/figures/*.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL = PROJECT_ROOT / "data" / "evaluation"
OUT = PROJECT_ROOT / "docs" / "figures"

# Palette catégorielle validée (3 premiers créneaux) ; les valeurs sont écrites
# sur les barres (contraste < 3:1 pour l'orange et le vert d'eau).
SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"
LANG_LABELS = {"ar": "Arabe", "en": "Anglais", "fr": "Français"}

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.spines.top": False,
    "axes.spines.right": False, "figure.dpi": 150,
})


def grouped_bars(categories, series, title, ylabel, filename, note=None):
    """categories : libellés de l'axe x ; series : liste de (nom, valeurs)."""
    n = len(series)
    width = 0.8 / n
    fig, ax = plt.subplots(figsize=(max(6, 1.3 * len(categories) + 2), 4))
    for i, (name, values) in enumerate(series):
        xs = [x + (i - (n - 1) / 2) * width for x in range(len(categories))]
        bars = ax.bar(xs, values, width=width * 0.92, color=SERIES[i % len(SERIES)],
                      label=name, edgecolor="white", linewidth=1.5, zorder=3)
        for bar, v in zip(bars, values):
            if pd.notna(v):
                ax.text(bar.get_x() + bar.get_width() / 2, v + 0.015, f"{v:.2f}",
                        ha="center", va="bottom", fontsize=8, color=TEXT)
    ax.set_xticks(range(len(categories)))
    ax.set_xticklabels(categories)
    ax.set_ylim(0, 1.1)
    ax.set_ylabel(ylabel)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8, zorder=0)
    ax.set_title(title, loc="left", color=TEXT, fontsize=12, pad=12)
    if n > 1:
        ax.legend(frameon=False, ncol=n, loc="upper right", bbox_to_anchor=(1, 1.12))
    if note:
        fig.text(0.01, 0.01, note, fontsize=8, color=TEXT_2)
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / filename, bbox_inches="tight")
    plt.close(fig)
    print("✓", OUT / filename)


def retrieval_figures():
    path = EVAL / "retrieval_final_summary.csv"
    if not path.exists():
        print("· absent :", path)
        return
    df = pd.read_csv(path)
    order = [s for s in ["dense", "dense+rerank", "adaptive_v2", "adaptive_v1", "hybrid",
                         "hybrid+rerank", "bm25"] if s in set(df.strategy)]
    d5 = df[df.top_k == 5].set_index("strategy").loc[order]
    grouped_bars(order, [("Recall@5", d5.recall_all.tolist()), ("MRR@5", d5.mrr_all.tolist())],
                 "Retrieval : stratégies comparées (56 questions)", "Score",
                 "fig1_retrieval_strategies.png",
                 note="Recherche globale sans filtre, qrels étendus. adaptive_v1 = pipeline d'origine.")
    main = [s for s in ["dense", "dense+rerank", "adaptive_v1"] if s in order]
    langs = [lang for lang in ["ar", "en", "fr"] if f"recall_{lang}" in d5.columns]
    grouped_bars([LANG_LABELS[lang] for lang in langs],
                 [(s, [d5.loc[s, f"recall_{lang}"] for lang in langs]) for s in main],
                 "Recall@5 par langue de la question", "Recall@5",
                 "fig2_retrieval_by_language.png",
                 note="30 questions en arabe, 11 en anglais, 15 en français. Pas de texte de loi en arabe dans le corpus.")


def by_language_figure(path, title, filename, label_map=None, note=None, skip=()):
    if not path.exists():
        print("· absent :", path)
        return
    df = pd.read_csv(path, index_col=0)
    langs = [lang for lang in ["ar", "en", "fr"] if lang in df.columns]
    rows = [r for r in df.index if r not in skip and df.loc[r, langs].notna().any()]
    labels = [(label_map or {}).get(r, r) for r in rows]
    grouped_bars(labels, [(LANG_LABELS[lang], df.loc[rows, lang].tolist()) for lang in langs],
                 title, "Score", filename, note=note)


def main():
    retrieval_figures()
    by_language_figure(EVAL / "ragas_summary.csv", "RAGAS par langue", "fig3_ragas_by_language.png",
                       note="Juge : openai/gpt-oss-120b. context_precision et factual_correctness non calculées (quota).")
    by_language_figure(EVAL / "citation_summary.csv", "Citations par langue",
                       "fig4_citations_by_language.png",
                       label_map={"status_completed": "Statut completed", "has_citation": "≥ 1 citation",
                                  "sentence_citation_rate": "Phrases citées",
                                  "unsupported_claims": "Affirm. non étayées\n(moyenne / réponse)",
                                  "article_mismatches": "Incohérences art.\n(moyenne / réponse)"},
                       skip=("citation_precision",),
                       note="Parmi les réponses qui citent, 100 % des identifiants [Sx] renvoient à une source existante.")


if __name__ == "__main__":
    sys.exit(main())
