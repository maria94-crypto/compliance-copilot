"""Compliance Copilot - interface Streamlit.

L'interface appelle l'API FastAPI. Lancer d'abord l'API :
    uvicorn src.api.main:app
puis, depuis la racine du projet (pour que .streamlit/config.toml soit lu) :
    streamlit run app/streamlit_app.py
"""

import base64
import html
import json
import os
import re
from pathlib import Path

import requests
import streamlit as st

API_URL = os.getenv("COMPLIANCE_API_URL", "http://localhost:8000")
REQUEST_TIMEOUT = 600  # la generation locale (Ollama, CPU) peut etre lente
LOGO_PATH = Path(__file__).parent / "assets" / "logo.svg"

DISCLAIMER = (
    "Compliance Copilot est un outil d'aide à la recherche juridique. "
    "Ses réponses ne constituent pas un avis juridique."
)

# Identifiants exacts des documents indexes dans Qdrant.
DOCUMENTS = {
    "TN_2004_63_FR": {"pays": "Tunisie", "loi": "Loi 2004-63", "langue": "fr", "version": "original"},
    "EU_GDPR_FR": {"pays": "UE", "loi": "RGPD", "langue": "fr", "version": "original"},
    "EU_GDPR_EN": {"pays": "UE", "loi": "RGPD", "langue": "en", "version": "original"},
    "EU_AI_ACT_FR": {"pays": "UE", "loi": "AI Act", "langue": "fr", "version": "original"},
    "EU_AI_ACT_EN": {"pays": "UE", "loi": "AI Act", "langue": "en", "version": "original"},
    "EU_AI_ACT_FR_CURRENT": {"pays": "UE", "loi": "AI Act", "langue": "fr", "version": "consolidée"},
    "EU_AI_ACT_EN_CURRENT": {"pays": "UE", "loi": "AI Act", "langue": "en", "version": "consolidée"},
}

LAW_IDS = {"Loi 2004-63": "TN_2004_63", "RGPD": "GDPR", "AI Act": "EU_AI_ACT"}

# Identité visuelle de chaque texte (badge + liseré des cartes de sources).
LAW_STYLE = {
    "Loi 2004-63": {"color": "#A23B2C", "bg": "#FBEDEA", "label": "Loi organique 2004-63"},
    "RGPD": {"color": "#1F5AA6", "bg": "#E8F0FB", "label": "RGPD (UE) 2016/679"},
    "AI Act": {"color": "#5B3F8C", "bg": "#F0EBF8", "label": "AI Act (UE) 2024/1689"},
}

VERDICT_STYLE = {
    "CONFORME": ("#1E7B4F", "#E4F4EA", "Conforme"),
    "PARTIELLEMENT CONFORME": ("#8A5A00", "#FFF4D6", "Partiellement conforme"),
    "NON CONFORME": ("#A1262B", "#FDE8E8", "Non conforme"),
    "INDÉTERMINÉ": ("#41506A", "#EAEFF6", "Indéterminé"),
}

STATUS_STYLE = {
    "completed": ("#1E7B4F", "#E4F4EA", "Citations vérifiées"),
    "citation_warning": ("#8A5A00", "#FFF4D6", "Citations à vérifier"),
    "no_context": ("#8A5A00", "#FFF4D6", "Aucun passage pertinent"),
    "awaiting_generator": ("#41506A", "#EAEFF6", "Passages trouvés, générateur absent"),
    "error": ("#A1262B", "#FDE8E8", "Erreur de traitement"),
}

CSS = """
<style>
:root {
  --navy: #13294B; --navy-2: #1B3A6B; --gold: #C8A24A; --ink: #1A2332;
  --muted: #5B6578; --line: #DCE3ED; --card: #FFFFFF;
}
html, body, [class*="css"] { font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif; }
.block-container { padding-top: 1.6rem; max-width: 1100px; }
#MainMenu, footer { visibility: hidden; }

/* ---- En-tête ---- */
.cc-hero { display: flex; align-items: center; gap: 18px; padding: 20px 24px;
  background: linear-gradient(120deg, #13294B 0%, #1B3A6B 60%, #24487F 100%);
  border-radius: 14px; color: #fff; box-shadow: 0 6px 18px rgba(19,41,75,.18); }
.cc-hero img { width: 58px; height: 58px; flex: none; }
.cc-hero h1 { font-size: 1.55rem; margin: 0; padding: 0; color: #fff; font-weight: 700; }
.cc-hero p { margin: 4px 0 0; color: #D7E0EE; font-size: .92rem; }
.cc-chips { margin-top: 10px; display: flex; gap: 8px; flex-wrap: wrap; }
.cc-chip { background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.22);
  color: #fff; border-radius: 999px; padding: 2px 10px; font-size: .78rem; }
.cc-disclaimer { margin: 12px 0 6px; padding: 9px 14px; border-left: 3px solid var(--gold);
  background: #FBF7EC; color: #5C4A1E; border-radius: 6px; font-size: .86rem; }

/* ---- Barre latérale ---- */
section[data-testid="stSidebar"] { border-right: 1px solid var(--line); }
section[data-testid="stSidebar"][data-collapsed="false"] { width: 340px !important; min-width: 340px !important; }
.cc-brand { display: flex; align-items: center; gap: 10px; padding: 2px 0 6px; }
.cc-brand img { width: 40px; height: 40px; }
.cc-brand b { color: var(--navy); font-size: 1.05rem; display: block; line-height: 1.15; }
.cc-brand span { color: var(--muted); font-size: .76rem; }
.cc-side-title { text-transform: uppercase; letter-spacing: .08em; font-size: .72rem;
  color: var(--muted); font-weight: 700; margin: 10px 0 0; padding-top: 10px;
  border-top: 1px solid var(--line); }
.cc-scope { font-size: .8rem; color: var(--muted); }
.cc-api { display: flex; align-items: center; gap: 8px; font-size: .82rem; padding: 8px 10px;
  border-radius: 8px; border: 1px solid var(--line); background: #fff; margin-top: 6px; }
.cc-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }

/* ---- Réponse ---- */
.cc-meta { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.cc-pill { display: inline-flex; align-items: center; border-radius: 999px;
  padding: 3px 11px; font-size: .78rem; font-weight: 600; border: 1px solid transparent; }
.cc-cite { display: inline-block; background: #E8EEF8; color: #1B3A6B; border: 1px solid #C9D6EA;
  border-radius: 5px; padding: 0 5px; font-size: .74rem; font-weight: 700; margin: 0 1px;
  vertical-align: 1px; line-height: 1.35; }
.cc-verdict { border-radius: 12px; padding: 14px 18px; border: 1px solid;
  display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.cc-verdict b { font-size: 1.12rem; letter-spacing: .02em; }
.cc-verdict span { font-size: .85rem; opacity: .85; }

/* ---- Sources ---- */
.cc-src-head { display: flex; align-items: baseline; justify-content: space-between;
  border-top: 1px solid var(--line); padding-top: 12px; margin-bottom: 8px; }
.cc-src-head h4 { margin: 0; padding: 0; font-size: .95rem; color: var(--navy); }
.cc-src-head span { color: var(--muted); font-size: .8rem; }
.cc-card { background: var(--card); border: 1px solid var(--line); border-left: 4px solid;
  border-radius: 10px; padding: 12px 14px; margin-bottom: 10px;
  box-shadow: 0 1px 2px rgba(19,41,75,.05); font-family: "Inter", "Segoe UI", system-ui, sans-serif; }
.cc-card-top { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cc-sid { background: var(--navy); color: #fff; border-radius: 6px; padding: 1px 7px;
  font-size: .75rem; font-weight: 700; }
.cc-law { border-radius: 999px; padding: 1px 9px; font-size: .74rem; font-weight: 700; }
.cc-art { font-weight: 700; color: var(--ink); font-size: .92rem; }
.cc-sub { color: var(--muted); font-size: .78rem; margin-top: 4px; }
.cc-rel { margin-left: auto; display: flex; align-items: center; gap: 6px; color: var(--muted);
  font-size: .74rem; }
.cc-bar { width: 70px; height: 6px; background: #E6EBF2; border-radius: 4px; overflow: hidden;
  display: inline-block; }
.cc-bar i { display: block; height: 100%; background: var(--navy-2); }
.cc-card details { margin-top: 8px; }
.cc-card summary { cursor: pointer; color: var(--navy-2); font-size: .8rem; font-weight: 600; }
.cc-excerpt { color: #2B3547; font-size: .86rem; line-height: 1.55; margin-top: 8px;
  white-space: pre-wrap; border-top: 1px dashed var(--line); padding-top: 8px; }
</style>
"""


# --------------------------------------------------------------------------- #
# Utilitaires d'affichage
# --------------------------------------------------------------------------- #
def _html(markup, container=st):
    """Affiche du HTML (st.html si disponible, sinon st.markdown)."""
    if hasattr(container, "html"):
        container.html(markup)
    else:
        container.markdown(markup, unsafe_allow_html=True)


def _logo_uri():
    try:
        data = LOGO_PATH.read_bytes()
    except OSError:
        return ""
    return "data:image/svg+xml;base64," + base64.b64encode(data).decode()


def _choice(label, options, default, key, multi=True, help=None, container=st.sidebar):
    """Sélection par boutons (pills / segmented control) avec repli sur multiselect / radio."""
    if multi and hasattr(container, "pills"):
        value = container.pills(label, options, default=default, selection_mode="multi",
                                key=key, help=help)
        return list(value or [])
    if not multi and hasattr(container, "segmented_control"):
        value = container.segmented_control(label, options, default=default, key=key, help=help)
        return value or default
    if multi:
        return container.multiselect(label, options, default=default, key=key, help=help)
    return container.radio(label, options, index=options.index(default), key=key, help=help)


def _law_label(src):
    doc = str(src.get("document_id") or "")
    if doc in DOCUMENTS:
        return DOCUMENTS[doc]["loi"]
    law = str(src.get("law") or "").upper()
    if "2004" in law or law.startswith("TN"):
        return "Loi 2004-63"
    if "AI" in law:
        return "AI Act"
    return "RGPD"


def _pill(color, bg, text):
    return (f'<span class="cc-pill" style="color:{color};background:{bg};border-color:{color}33">'
            f'{html.escape(text)}</span>')


def _format_answer(answer):
    """Transforme [S1], [S2]… en petites étiquettes ; neutralise le HTML du modèle."""
    safe = answer.replace("<", "&lt;")
    return re.sub(r"\[S(\d+)\]", r'<span class="cc-cite">S\1</span>', safe)


# --------------------------------------------------------------------------- #
# Appels API
# --------------------------------------------------------------------------- #
def api_health():
    try:
        r = requests.get(f"{API_URL}/health", timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.RequestException:
        return None


def _post(endpoint, payload):
    r = requests.post(f"{API_URL}{endpoint}", json=payload, timeout=REQUEST_TIMEOUT)
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        raise RuntimeError(f"Erreur API {r.status_code} : {detail}")
    return r.json()


def _doc_filter(filters):
    # Tous les documents sélectionnés = aucun filtre (laisse l'agent choisir les versions).
    ids = filters["document_ids"]
    return None if not ids or len(ids) == len(DOCUMENTS) else ids


def api_ask(question, filters, use_agent):
    payload = {"question": question, "document_ids": _doc_filter(filters),
               "laws": filters["laws"]}
    return _post("/agent" if use_agent else "/ask", payload)


def api_check_clause(clause, filters):
    return _post("/check-clause", {"clause": clause, "laws": filters["laws"],
                                   "document_ids": _doc_filter(filters)})


# --------------------------------------------------------------------------- #
# Barre latérale
# --------------------------------------------------------------------------- #
def sidebar_brand():
    _html(f'<div class="cc-brand"><img src="{_logo_uri()}" alt=""/>'
          '<div><b>Compliance Copilot</b><span>Assistant de conformité juridique</span></div></div>',
          st.sidebar)


def _side_title(text):
    st.sidebar.markdown(f'<div class="cc-side-title">{text}</div>', unsafe_allow_html=True)


def sidebar_filters():
    sb = st.sidebar

    _side_title("Périmètre juridique")
    pays = _choice("Juridiction", ["Tunisie", "UE"], ["Tunisie", "UE"], "f_pays")
    lois = _choice("Textes", ["Loi 2004-63", "RGPD", "AI Act"],
                   ["Loi 2004-63", "RGPD", "AI Act"], "f_lois")

    _side_title("Textes sources")
    langues = _choice(
        "Langue des textes", ["fr", "en"], ["fr", "en"], "f_langues",
        help="Le corpus ne contient pas de version arabe des lois. Vous pouvez poser "
             "la question en arabe : la recherche se fait dans les textes FR/EN.")
    version = _choice("Version de l'AI Act", ["Toutes", "Originale", "Consolidée"], "Toutes",
                      "f_version", multi=False)
    version = {"Originale": "original", "Consolidée": "consolidée"}.get(version, "Toutes")

    selected = [
        doc_id for doc_id, m in DOCUMENTS.items()
        if m["pays"] in pays
        and m["loi"] in lois
        and m["langue"] in langues
        and (m["loi"] != "AI Act" or version == "Toutes" or m["version"] == version)
    ]
    sb.markdown(f'<div class="cc-scope">{len(selected)} document(s) sur {len(DOCUMENTS)} '
                'dans le périmètre</div>', unsafe_allow_html=True)

    _side_title("Options")
    use_agent = sb.toggle(
        "Agent LangGraph", value=True,
        help="Routage automatique (simple / comparatif), recherche par juridiction et "
             "régénération si les citations sont invalides. Désactivé : RAG de base.")
    show_details = sb.toggle(
        "Détails techniques", value=False,
        help="Affiche la validation des citations, les étapes de l'agent et la réponse JSON.")

    health = api_health()
    color, text = ("#1E7B4F", "API connectée") if health else ("#A1262B", "API injoignable")
    _side_title("Service")
    sb.markdown(f'<div class="cc-api"><span class="cc-dot" style="background:{color}"></span>'
                f'{text}</div>', unsafe_allow_html=True)
    if not health:
        sb.caption("Lancez : `uvicorn src.api.main:app`")

    # On n'envoie `laws` que si l'utilisateur a restreint les lois : sinon l'agent
    # détecte lui-même les lois citées dans la question.
    laws = None
    if set(lois) != set(LAW_IDS):
        laws = [LAW_IDS[label] for label in lois] or None
    return {"document_ids": selected, "laws": laws, "use_agent": use_agent,
            "show_details": show_details}


# --------------------------------------------------------------------------- #
# Affichage d'une réponse
# --------------------------------------------------------------------------- #
def _first(result, *keys):
    for k in keys:
        if isinstance(result, dict) and result.get(k):
            return result[k]
    return None


def render_sources(sources):
    count = len(sources)
    plural = "s" if count > 1 else ""
    cards = [f'<div class="cc-src-head"><h4>Sources juridiques</h4>'
             f'<span>{count} passage{plural} récupéré{plural}</span></div>']
    for i, src in enumerate(sources, 1):
        if not isinstance(src, dict):
            cards.append(f'<div class="cc-card" style="border-left-color:#41506A">'
                         f'<div class="cc-excerpt">{html.escape(str(src)[:1500])}</div></div>')
            continue
        law = _law_label(src)
        style = LAW_STYLE.get(law, LAW_STYLE["RGPD"])
        sid = src.get("source_id") or f"S{i}"
        art = src.get("article_number") or src.get("article")
        title = src.get("article_title") or src.get("title")
        heading = f"Article {art}" if art not in (None, "", "None") else "Préambule (considérant)"
        if title:
            heading += f" — {title}"

        doc = str(src.get("document_id") or "")
        meta = DOCUMENTS.get(doc, {})
        sub = [style["label"]]
        lang = src.get("language") or meta.get("langue")
        if lang:
            sub.append(str(lang).upper())
        if meta.get("loi") == "AI Act":
            sub.append("version " + meta.get("version", ""))
        p1, p2 = src.get("start_page"), src.get("end_page")
        if p1:
            sub.append(f"p. {p1}" + (f"–{p2}" if p2 and p2 != p1 else ""))

        score = src.get("rerank_score", src.get("score"))
        rel = ""
        if isinstance(score, (int, float)):
            width = max(4, min(100, round(float(score) * 100)))
            rel = (f'<span class="cc-rel">pertinence <span class="cc-bar"><i style="width:{width}%">'
                   f'</i></span>{float(score):.2f}</span>')

        text = (src.get("text") or src.get("excerpt") or src.get("content")
                or src.get("chunk_text") or "")
        excerpt = ""
        if text:
            more = "…" if len(text) > 2500 else ""
            excerpt = (f'<details><summary>Lire l\'extrait</summary>'
                       f'<div class="cc-excerpt">{html.escape(text[:2500])}{more}</div></details>')

        cards.append(
            f'<div class="cc-card" style="border-left-color:{style["color"]}">'
            f'<div class="cc-card-top"><span class="cc-sid">{html.escape(str(sid))}</span>'
            f'<span class="cc-law" style="color:{style["color"]};background:{style["bg"]}">'
            f'{html.escape(law)}</span><span class="cc-art">{html.escape(heading)}</span>{rel}</div>'
            f'<div class="cc-sub">{html.escape(" · ".join(sub))}</div>{excerpt}</div>')
    _html(CSS + "".join(cards))


def render_result(result, show_details=False):
    if not isinstance(result, dict):
        st.markdown(str(result))
        return

    verdict = result.get("verdict")
    if verdict:
        color, bg, label = VERDICT_STYLE.get(verdict, VERDICT_STYLE["INDÉTERMINÉ"])
        laws = ", ".join(result.get("laws_checked") or [])
        detail = html.escape("Textes vérifiés : " + laws) if laws else ""
        _html(CSS + f'<div class="cc-verdict" style="color:{color};background:{bg};'
              f'border-color:{color}55"><b>Verdict : {html.escape(label)}</b>'
              f'<span>{detail}</span></div>')

    pills = []
    status = result.get("status")
    if status in STATUS_STYLE:
        pills.append(_pill(*STATUS_STYLE[status]))
    if result.get("mode") == "comparative":
        pills.append(_pill("#1B3A6B", "#E8EEF8", "Analyse comparative"))
        for law in result.get("laws_covered") or []:
            label = _law_label({"law": law})
            style = LAW_STYLE[label]
            pills.append(_pill(style["color"], style["bg"], label))
    if pills:
        _html(CSS + f'<div class="cc-meta">{"".join(pills)}</div>')

    answer = _first(result, "answer", "analysis", "response", "formatted_answer")
    if answer:
        st.markdown(_format_answer(answer), unsafe_allow_html=True)
    else:
        st.markdown("_Pas de réponse générée._")

    sources = _first(result, "sources", "contexts", "retrieved_chunks", "documents")
    if sources:
        render_sources(sources)

    if not show_details:
        return

    # Détails techniques : masqués par défaut (option « Détails techniques »).
    validation = _first(result, "citation_validation")
    if validation:
        with st.expander("Validation des citations"):
            st.json(validation)
    trace = result.get("agent_trace")
    if trace:
        with st.expander("Étapes de l'agent"):
            for step in trace:
                st.markdown(f"- `{step}`")
    with st.expander("Réponse brute (JSON)"):
        st.code(json.dumps(result, ensure_ascii=False, indent=2), language="json")


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #
def hero(title, subtitle):
    chips = "".join(f'<span class="cc-chip">{c}</span>'
                    for c in ("Loi organique 2004-63", "RGPD", "AI Act", "FR · EN · AR"))
    _html(CSS + f'<div class="cc-hero"><img src="{_logo_uri()}" alt=""/><div><h1>{title}</h1>'
          f'<p>{subtitle}</p><div class="cc-chips">{chips}</div></div></div>'
          f'<div class="cc-disclaimer">{DISCLAIMER}</div>')


AVATARS = {"user": ":material/person:", "assistant": ":material/balance:"}


def _chat(role):
    try:
        return st.chat_message(role, avatar=AVATARS[role])
    except Exception:  # noqa: BLE001  (anciennes versions sans icônes Material)
        return st.chat_message(role)


def page_chat(filters):
    hero("Assistant juridique",
         "Questions sur la protection des données et la réglementation de l'IA, "
         "avec citation systématique des articles.")

    if "history" not in st.session_state:
        st.session_state.history = []

    for turn in st.session_state.history:
        with _chat("user"):
            st.markdown(turn["question"])
        with _chat("assistant"):
            render_result(turn["result"], filters.get("show_details", False))

    question = st.chat_input("Posez votre question juridique…")
    if question:
        if not filters["document_ids"]:
            st.warning("Sélectionnez au moins un texte dans le périmètre juridique.")
            return
        with _chat("user"):
            st.markdown(question)
        with _chat("assistant"):
            with st.spinner("Recherche des articles et rédaction de la réponse…"):
                try:
                    result = api_ask(question, filters, filters["use_agent"])
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))
                    return
            render_result(result, filters.get("show_details", False))
        st.session_state.history.append({"question": question, "result": result})

    if st.session_state.history and st.button("Nouvelle conversation"):
        st.session_state.history = []
        st.rerun()


def page_clause(filters):
    hero("Vérification de clause",
         "Analyse d'une clause contractuelle au regard de la loi 2004-63, du RGPD et de l'AI Act.")

    clause = st.text_area(
        "Clause à analyser",
        height=180,
        placeholder="Ex. : Le prestataire pourra transférer les données personnelles des clients "
                    "vers tout pays tiers sans information préalable…",
    )
    st.caption("Textes de référence : " + (", ".join(filters["laws"]) if filters["laws"]
                                            else "détectés automatiquement (par défaut : loi 2004-63 et RGPD)"))

    if st.button("Analyser la conformité", type="primary", disabled=not clause.strip()):
        if len(clause.strip()) < 10:
            st.warning("La clause est trop courte.")
            return
        with st.spinner("Analyse de la clause en cours…"):
            try:
                result = api_check_clause(clause.strip(), filters)
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
                return
        render_result(result, filters.get("show_details", False))


def main():
    st.set_page_config(page_title="Compliance Copilot", page_icon="⚖️", layout="wide",
                       initial_sidebar_state="expanded")
    # CSS global (barre latérale, mise en page) ; les blocs st.html reçoivent aussi le CSS
    # car ils sont isolés du reste de la page.
    st.markdown(CSS, unsafe_allow_html=True)
    sidebar_brand()
    page = _choice("Espace de travail", ["Questions", "Analyse de clause"],
                   "Questions", "page", multi=False)
    filters = sidebar_filters()
    if page == "Questions":
        page_chat(filters)
    else:
        page_clause(filters)


if __name__ == "__main__":
    main()
