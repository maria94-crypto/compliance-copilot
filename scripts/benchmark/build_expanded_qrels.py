
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

QRELS_PATH = PROJECT_ROOT / "data/benchmark/qrels.json"
OUTPUT_PATH = PROJECT_ROOT / "data/benchmark/qrels_expanded.json"
TREC_PATH = PROJECT_ROOT / "data/benchmark/qrels_expanded_trec.json"

# Chunks pertinents supplémentaires validés manuellement.
ADDITIONS = {
    "Q006": ["191"],
    "Q010": ["1234"],
    "Q012": ["648"],
    "Q016": ["387"],
    "Q020": ["883"],
    "Q040": ["1416"],
    "Q042": ["895"],
    "Q054": ["388"],
}

# Faux positifs identifiés lors de l'audit manuel.
REMOVALS = {
    "Q020": ["1409"],
    "Q037": ["197"],
}


def main():
    with open(QRELS_PATH, "r", encoding="utf-8") as f:
        qrels = json.load(f)

    expanded = {
        query_id: list(dict.fromkeys(map(str, point_ids)))
        for query_id, point_ids in qrels.items()
    }

    added_count = 0
    removed_count = 0

    # Ajouter les équivalents pertinents.
    for query_id, point_ids in ADDITIONS.items():
        if query_id not in expanded:
            raise ValueError(f"Question absente des qrels : {query_id}")

        for point_id in point_ids:
            if point_id not in expanded[query_id]:
                expanded[query_id].append(point_id)
                added_count += 1

    # Retirer les faux positifs validés.
    for query_id, point_ids in REMOVALS.items():
        if query_id not in expanded:
            raise ValueError(f"Question absente des qrels : {query_id}")

        for point_id in point_ids:
            if point_id in expanded[query_id]:
                expanded[query_id].remove(point_id)
                removed_count += 1

    trec = {
        query_id: {point_id: 1 for point_id in point_ids}
        for query_id, point_ids in expanded.items()
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(expanded, f, ensure_ascii=False, indent=2)

    with open(TREC_PATH, "w", encoding="utf-8") as f:
        json.dump(trec, f, ensure_ascii=False, indent=2)

    print("\nQrels enrichis créés.")
    print(f"Questions : {len(expanded)}")
    print(f"Chunks ajoutés : {added_count}")
    print(f"Chunks retirés : {removed_count}")

    for query_id in ["Q006", "Q012", "Q016", "Q020", "Q037", "Q040", "Q042"]:
        print(f"{query_id}: {expanded.get(query_id)}")

    print(f"\nJSON : {OUTPUT_PATH}")
    print(f"TREC : {TREC_PATH}")


if __name__ == "__main__":
    main()
