"""Client MCP de démonstration : lance le serveur et appelle ses outils.

Usage (depuis la racine du projet, Qdrant démarré) :
    python scripts/mcp_client_demo.py            # outils sans LLM
    python scripts/mcp_client_demo.py --with-llm # + compare / clause (Ollama)
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


def show(title, result):
    print(f"\n=== {title} ===")
    for block in result.content:
        text = getattr(block, "text", str(block))
        try:
            print(json.dumps(json.loads(text), ensure_ascii=False, indent=2)[:3000])
        except ValueError:
            print(text[:3000])


async def main(with_llm):
    params = StdioServerParameters(command=sys.executable, args=["-m", "src.mcp_server.server"],
                                   cwd=str(ROOT))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("Outils disponibles :", [t.name for t in tools.tools])

            show("search_law", await session.call_tool("search_law", {
                "query": "conditions de licéité du traitement des données personnelles",
                "laws": ["GDPR"], "top_k": 3}))
            show("get_article", await session.call_tool("get_article", {
                "document_id": "EU_GDPR_FR", "article_number": "6"}))

            if with_llm:
                show("compare_jurisdictions", await session.call_tool("compare_jurisdictions", {
                    "question": "Quelles sont les conditions du consentement de la personne concernée ?",
                    "laws": ["TN_2004_63", "GDPR"]}))
                show("check_clause_compliance", await session.call_tool("check_clause_compliance", {
                    "clause": "Le prestataire peut transférer les données personnelles des clients vers "
                              "tout pays tiers sans en informer les personnes concernées."}))


if __name__ == "__main__":
    asyncio.run(main("--with-llm" in sys.argv))