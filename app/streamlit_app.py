"""Compliance Copilot - interface Streamlit.

L'interface appelle l'API FastAPI existante (POST /ask). Lancer d'abord l'API :
    uvicorn src.api.main:app --reload
puis :
    streamlit run app/streamlit_app.py
"""

import json
import os

import requests
import streamlit as st

API_URL = os.getenv("COMPLIANCE_API_URL", "http://localhost:8000")
REQUEST_TIMEOUT = 600  # la generation locale (Ollama, CPU) peut etre lente

DISCLAIMER = (
    "⚠️ Compliance Copilot est un outil d'aide à la recherche. "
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

VERDICT_STYLES = {
    "CONFORME": "success", "PARTIELLEMENT CONFORME": "warning",
    "NON CONFORME": "error", "INDÉTERMINÉ": "info",
}

STATUS_LABELS = {
    "completed": ("success", "Réponse complète, citations validées"),
    "citation_warning": ("warning", "Réponse générée, mais certaines citations n'ont pas pu être vérifiées"),
    "no_context": ("warning", "Aucun passage pertinent trouvé dans le corpus"),
    "awaiting_generator": ("info", "Passages trouvés, mais aucun générateur n'est configuré"),
    "error": ("error", "Erreur pendant le traitement"),
}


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
# Filtres
# --------------------------------------------------------------------------- #
def sidebar_filters():
    st.sidebar.header("Filtres")
    pays = st.sidebar.multiselect("Pays / juridiction", ["Tunisie", "UE"], default=["Tunisie", "UE"])
    lois = st.sidebar.multiselect("Loi", ["Loi 2004-63", "RGPD", "AI Act"], default=["Loi 2004-63", "RGPD", "AI Act"])
    langues = st.sidebar.multiselect(
        "Langue des textes sources", ["fr", "en"], default=["fr", "en"],
        help="Le corpus ne contient pas de version arabe des lois. "
             "Vous pouvez poser la question en arabe : la recherche se fait dans les textes FR/EN.",
    )
    version = st.sidebar.radio("Version de l'AI Act", ["Toutes", "original", "consolidée"], index=0)

    selected = [
        doc_id for doc_id, m in DOCUMENTS.items()
        if m["pays"] in pays
        and m["loi"] in lois
        and m["langue"] in langues
        and (m["loi"] != "AI Act" or version == "Toutes" or m["version"] == version)
    ]
    st.sidebar.caption(f"Documents interrogés : {len(selected)} / {len(DOCUMENTS)}")
    with st.sidebar.expander("Détail"):
        st.write(selected or "Aucun")

    health = api_health()
    st.sidebar.divider()
    if health:
        st.sidebar.success(f"API connectée ({API_URL})")
    else:
        st.sidebar.error(f"API injoignable sur {API_URL}. Lancez : uvicorn src.api.main:app")

    use_agent = st.sidebar.toggle(
        "Mode agent (LangGraph)", value=True,
        help="Routage automatique (simple / comparatif), recherche par juridiction "
             "et régénération si les citations sont invalides. Désactivé : RAG de base (/ask).")

    # On n'envoie `laws` que si l'utilisateur a restreint les lois : sinon l'agent
    # détecte lui-même les lois citées dans la question.
    laws = None
    if set(lois) != set(LAW_IDS):
        laws = [LAW_IDS[label] for label in lois] or None
    return {"document_ids": selected, "laws": laws, "use_agent": use_agent}


# --------------------------------------------------------------------------- #
# Affichage d'une reponse (robuste aux variantes du format de sortie)
# --------------------------------------------------------------------------- #
def _first(result, *keys):
    for k in keys:
        if isinstance(result, dict) and result.get(k):
            return result[k]
    return None


def render_result(result):
    status = result.get("status") if isinstance(result, dict) else None
    if status in STATUS_LABELS:
        kind, label = STATUS_LABELS[status]
        getattr(st, kind)(f"Statut : {label}")

    verdict = result.get("verdict") if isinstance(result, dict) else None
    if verdict:
        getattr(st, VERDICT_STYLES.get(verdict, "info"))(f"Verdict : **{verdict}**")

    if isinstance(result, dict) and result.get("mode") == "comparative":
        st.caption("Mode comparatif · juridictions couvertes : "
                   + ", ".join(result.get("laws_covered") or []))

    answer = _first(result, "answer", "response", "formatted_answer")
    st.markdown(answer if answer else "_Pas de réponse générée._")

    citations = _first(result, "citations", "cited_articles")
    if citations:
        st.markdown("**Articles cités**")
        st.write(citations)

    validation = _first(result, "citation_validation")
    if validation:
        with st.expander("Validation des citations"):
            st.json(validation)

    sources = _first(result, "sources", "contexts", "retrieved_chunks", "documents")
    if sources:
        with st.expander(f"Sources récupérées ({len(sources)})", expanded=False):
            for i, src in enumerate(sources, 1):
                if isinstance(src, dict):
                    title = " · ".join(
                        str(src[k]) for k in ("document_id", "law", "article", "article_number", "language")
                        if src.get(k)
                    ) or f"Source {i}"
                    st.markdown(f"**{i}. {title}**")
                    text = src.get("text") or src.get("content") or src.get("chunk_text")
                    if text:
                        st.caption(text[:1200] + ("…" if len(text) > 1200 else ""))
                    score = src.get("score")
                    if score is not None:
                        st.caption(f"score : {score:.3f}" if isinstance(score, (int, float)) else f"score : {score}")
                else:
                    st.markdown(f"**{i}.** {str(src)[:1200]}")

    trace = result.get("agent_trace") if isinstance(result, dict) else None
    if trace:
        with st.expander("Étapes de l'agent"):
            for step in trace:
                st.markdown(f"- `{step}`")

    with st.expander("Réponse brute (JSON)"):
        st.code(json.dumps(result, ensure_ascii=False, indent=2), language="json")


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #
def page_chat(filters):
    st.title("⚖️ Compliance Copilot")
    st.caption("Loi tunisienne 2004-63 · RGPD · AI Act : questions en français, anglais ou arabe")
    st.info(DISCLAIMER)

    if "history" not in st.session_state:
        st.session_state.history = []

    for turn in st.session_state.history:
        with st.chat_message("user"):
            st.markdown(turn["question"])
        with st.chat_message("assistant"):
            render_result(turn["result"])

    question = st.chat_input("Posez votre question juridique…")
    if question:
        if not filters["document_ids"]:
            st.warning("Sélectionnez au moins un document dans les filtres.")
            return
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Recherche et génération en cours…"):
                try:
                    result = api_ask(question, filters, filters["use_agent"])
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))
                    return
            render_result(result)
        st.session_state.history.append({"question": question, "result": result})

    if st.session_state.history and st.button("Effacer la conversation"):
        st.session_state.history = []
        st.rerun()


def page_clause(filters):
    st.title("📝 Vérification d'une clause")
    st.info(DISCLAIMER)

    clause = st.text_area(
        "Collez la clause à vérifier",
        height=200,
        placeholder="Ex. : Le prestataire pourra transférer les données personnelles des clients "
                    "vers tout pays tiers sans information préalable…",
    )
    st.caption("Textes de référence : " + (", ".join(filters["laws"]) if filters["laws"]
                                            else "détectés automatiquement (par défaut : loi 2004-63 + RGPD)"))

    if st.button("Vérifier la conformité", type="primary", disabled=not clause.strip()):
        if len(clause.strip()) < 10:
            st.warning("La clause est trop courte.")
            return
        with st.spinner("Analyse en cours…"):
            try:
                result = api_check_clause(clause.strip(), filters)
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
                return
        render_result(result)


def main():
    st.set_page_config(page_title="Compliance Copilot", page_icon="⚖️", layout="wide")
    page = st.sidebar.radio("Page", ["Assistant juridique", "Vérification de clause"])
    filters = sidebar_filters()
    if page == "Assistant juridique":
        page_chat(filters)
    else:
        page_clause(filters)


if __name__ == "__main__":
    main()
