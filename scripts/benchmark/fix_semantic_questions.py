
import json
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

QUESTIONS_FILE = PROJECT_ROOT / "data/benchmark/questions.jsonl"
BACKUP_FILE = PROJECT_ROOT / "data/benchmark/questions_before_semantic_fix.jsonl"

CORRECTIONS = {
    "Q010": {
        "question": "ما هي المجالات الرئيسية التي ينظمها قانون الذكاء الاصطناعي وفقًا للمادة الأولى؟",
        "answer": (
            "ينظم القانون سبعة مجالات رئيسية: القواعد الموحدة لطرح أنظمة الذكاء "
            "الاصطناعي في السوق واستخدامها، وحظر بعض ممارسات الذكاء الاصطناعي، "
            "ومتطلبات الأنظمة عالية المخاطر، وقواعد الشفافية، وطرح نماذج الذكاء "
            "الاصطناعي للأغراض العامة في السوق، ومراقبة السوق والحوكمة وإنفاذ "
            "القواعد، وأخيرًا تدابير دعم الابتكار، مع التركيز على المؤسسات "
            "الصغيرة والمتوسطة والشركات الناشئة."
        )
    },
    "Q012": {
        "question": "ما الفئة من المؤسسات التي يوليها النص اهتمامًا خاصًا ضمن تدابير دعم الابتكار؟",
        "answer": (
            "يولي النص اهتمامًا خاصًا بالمؤسسات الصغيرة والمتوسطة، "
            "بما في ذلك الشركات الناشئة."
        )
    },
    "Q040": {
        "question": "ما الدور الذي تؤديه لجنة الذكاء الاصطناعي وفقًا للفقرة الثالثة من المادة 4؟",
        "answer": (
            "تعتمد لجنة الذكاء الاصطناعي توصيات لمساعدة المفوضية الأوروبية "
            "والدول الأعضاء على تعزيز الإلمام بالذكاء الاصطناعي، مع مراعاة "
            "أطر الكفاءات الأوروبية، بما في ذلك تحديد أهداف مشتركة."
        )
    },
    "Q042": {
        "question": "ما الأطر التي يجب على المجلس مراعاتها عند إعداد توصياته وفقًا للفقرة الثالثة من المادة 4؟",
        "answer": (
            "يجب على المجلس مراعاة أطر الكفاءات الأوروبية عند إعداد توصياته "
            "لدعم المفوضية الأوروبية والدول الأعضاء في تعزيز الإلمام "
            "بالذكاء الاصطناعي."
        )
    }
}


def main():
    if not QUESTIONS_FILE.exists():
        raise FileNotFoundError(QUESTIONS_FILE)

    if not BACKUP_FILE.exists():
        shutil.copy2(QUESTIONS_FILE, BACKUP_FILE)
        print("Sauvegarde créée :", BACKUP_FILE)

    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        questions = [json.loads(line) for line in f if line.strip()]

    updated = []

    for item in questions:
        qid = item.get("query_id")

        if qid in CORRECTIONS:
            item["question"] = CORRECTIONS[qid]["question"]
            item["answer"] = CORRECTIONS[qid]["answer"]
            updated.append(qid)

    missing = set(CORRECTIONS) - set(updated)

    if missing:
        raise ValueError(f"Questions introuvables : {missing}")

    with open(QUESTIONS_FILE, "w", encoding="utf-8") as f:
        for item in questions:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print("\nQuestions corrigées :", len(updated))
    print("IDs :", ", ".join(updated))
    print("Total :", len(questions))


if __name__ == "__main__":
    main()
