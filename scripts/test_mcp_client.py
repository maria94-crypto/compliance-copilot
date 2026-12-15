
import asyncio
import sys
import json

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters


async def main():
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp.server"],
    )

    print("Connexion au serveur MCP...")

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:

            await session.initialize()
            print("Connexion MCP réussie.\n")

            # 1. Découvrir les outils
            tools_response = await session.list_tools()

            print("OUTILS DISPONIBLES :")
            for tool in tools_response.tools:
                print(f"- {tool.name}: {tool.description}")

            # 2. Tester search_law
            print("\n" + "=" * 50)
            print("TEST 1 : search_law")
            print("=" * 50)

            search_result = await session.call_tool(
                "search_law",
                arguments={
                    "question": (
                        "Quelles sont les obligations de sécurité "
                        "du responsable du traitement des données personnelles ?"
                    ),
                    "top_k": 3,
                    "document_ids": ["TN_2004_63_FR"],
                },
            )

            print("Erreur MCP :", search_result.is_error)
            for item in search_result.content:
                if hasattr(item, "text"):
                    print(item.text)

            # 3. Tester get_article
            print("\n" + "=" * 50)
            print("TEST 2 : get_article")
            print("=" * 50)

            article_result = await session.call_tool(
                "get_article",
                arguments={
                    "document_id": "EU_GDPR_FR",
                    "article_number": "5",
                },
            )

            print("Erreur MCP :", article_result.is_error)
            for item in article_result.content:
                if hasattr(item, "text"):
                    print(item.text)

                        # 4. Tester compare_jurisdictions
            print("\n" + "=" * 50)
            print("TEST 3 : compare_jurisdictions")
            print("=" * 50)

            comparison_result = await session.call_tool(
                "compare_jurisdictions",
                arguments={
                    "question": (
                        "Quelles sont les obligations de sécurité "
                        "pour la protection des données personnelles ?"
                    ),
                    "languages": ["fr"],
                },
            )

            print("Erreur MCP :", comparison_result.is_error)
            for item in comparison_result.content:
                if hasattr(item, "text"):
                    print(item.text)

            # 5. Tester check_clause_compliance
            print("\n" + "=" * 50)
            print("TEST 4 : check_clause_compliance")
            print("=" * 50)

            clause_result = await session.call_tool(
                "check_clause_compliance",
                arguments={
                    "clause": (
                        "Les données personnelles des utilisateurs "
                        "peuvent être conservées indéfiniment et "
                        "partagées avec des partenaires commerciaux "
                        "sans information préalable."
                    ),
                    "jurisdictions": ["TN_2004_63", "GDPR"],
                    "languages": ["fr"],
                },
            )

            print("Erreur MCP :", clause_result.is_error)
            for item in clause_result.content:
                if hasattr(item, "text"):
                    print(item.text)

            print("\nTests terminés.")


if __name__ == "__main__":
    asyncio.run(main())
