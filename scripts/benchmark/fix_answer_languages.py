
import json
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

QUESTIONS_FILE = PROJECT_ROOT / "data/benchmark/questions.jsonl"
BACKUP_FILE = PROJECT_ROOT / "data/benchmark/questions_before_language_fix.jsonl"

# Traductions arabes fidèles aux passages juridiques originaux.
ARABIC_ANSWERS = {
    "Q018": (
        "معالجة البيانات من قبل السلطات المختصة لأغراض الوقاية من الجرائم "
        "أو التحقيق فيها أو كشفها أو ملاحقتها قضائيًا، أو تنفيذ العقوبات "
        "الجنائية، بما في ذلك الحماية من التهديدات التي تمس الأمن العام "
        "والوقاية منها."
    ),

    "Q020": (
        "لا ينطبق هذا التنظيم على المجالات الخارجة عن نطاق تطبيق قانون الاتحاد "
        "الأوروبي، ولا يمس باختصاصات الدول الأعضاء في مجال الأمن القومي. "
        "كما لا ينطبق على أنظمة الذكاء الاصطناعي التي تُطرح في السوق أو توضع "
        "في الخدمة أو تُستخدم حصريًا لأغراض عسكرية أو دفاعية أو متعلقة بالأمن "
        "القومي، ولا على الأنظمة التي لا تُطرح في السوق أو لا توضع في الخدمة "
        "داخل الاتحاد الأوروبي عندما تُستخدم مخرجاتها داخل الاتحاد حصريًا "
        "لهذه الأغراض."
    ),

    "Q024": (
        "يشمل النص مقدمي أنظمة الذكاء الاصطناعي الذين يطرحون هذه الأنظمة "
        "في السوق أو يضعونها في الخدمة داخل الاتحاد الأوروبي، وكذلك مقدمي "
        "نماذج الذكاء الاصطناعي للأغراض العامة الذين يطرحونها في السوق داخل "
        "الاتحاد، سواء كانوا مقيمين أو مستقرين داخل الاتحاد أو في دولة ثالثة."
    ),

    "Q028": (
        "ينطبق التنظيم عندما يعالج مراقب أو معالج غير مستقر في الاتحاد "
        "الأوروبي بيانات شخصية لأشخاص موجودين في الاتحاد، وتكون أنشطة "
        "المعالجة مرتبطة بعرض سلع أو خدمات عليهم، سواء طُلب منهم دفع مقابل "
        "أم لا، أو بمراقبة سلوكهم داخل الاتحاد الأوروبي."
    ),

    "Q030": (
        "المُنشِّر هو شخص طبيعي أو اعتباري، أو سلطة عامة، أو وكالة، "
        "أو هيئة أخرى تستخدم نظام ذكاء اصطناعي تحت سلطتها الخاصة، "
        "باستثناء استخدام هذا النظام في إطار نشاط شخصي ذي طابع غير مهني."
    ),

    "Q037": (
        "الموافقة هي إبداء الشخص المعني إرادة حرة ومحددة ومستنيرة لا لبس فيها، "
        "يقبل بموجبها، من خلال تصريح أو إجراء إيجابي واضح، معالجة البيانات "
        "الشخصية المتعلقة به."
    ),

    "Q042": (
        "يتولى المجلس اعتماد توصيات، مع مراعاة أطر الكفاءات الأوروبية، "
        "لدعم المفوضية الأوروبية والدول الأعضاء في تعزيز الإلمام بالذكاء "
        "الاصطناعي المطلوب بموجب الفقرة الأولى، بما في ذلك تحديد أهداف مشتركة."
    )
}


def main():

    # Sauvegarde avant toute modification.
    if not BACKUP_FILE.exists():
        shutil.copy2(QUESTIONS_FILE, BACKUP_FILE)
        print("Sauvegarde créée :", BACKUP_FILE)
    else:
        print("Sauvegarde déjà existante :", BACKUP_FILE)

    questions = []

    with open(QUESTIONS_FILE, encoding="utf-8") as file:
        for line in file:
            if line.strip():
                questions.append(json.loads(line))

    corrected = []

    for question in questions:
        qid = question.get("query_id")

        if qid in ARABIC_ANSWERS:
            question["answer"] = ARABIC_ANSWERS[qid]
            corrected.append(qid)

    if set(corrected) != set(ARABIC_ANSWERS):
        missing = set(ARABIC_ANSWERS) - set(corrected)
        raise ValueError(f"Questions introuvables : {missing}")

    with open(QUESTIONS_FILE, "w", encoding="utf-8") as file:
        for question in questions:
            file.write(
                json.dumps(question, ensure_ascii=False) + "\n"
            )

    print("\nRéponses corrigées :", len(corrected))
    print("IDs :", ", ".join(corrected))
    print("Questions totales :", len(questions))


if __name__ == "__main__":
    main()
