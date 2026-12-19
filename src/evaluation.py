import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from gigachat import GigaChat

from retrieval import ChunkIndex
from rag import ask, format_context

load_dotenv()

CREDENTIALS = os.getenv("GIGACHAT_CREDENTIALS")
SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat-3-Ultra")


def evaluate_context_recall(giga: GigaChat, question: str, reference: str, chunks: list[dict]) -> float:
    """Оценивает, насколько найденные фрагменты покрывают эталонный ответ.
    Возвращает float от 0.0 до 1.0."""
    context_text = format_context(chunks)
    prompt = f"""Оцени, насколько информация в приведённых фрагментах покрывает эталонный ответ на вопрос.
Вопрос: {question}
Эталонный ответ: {reference}

Фрагменты:
{context_text}

Верни ТОЛЬКО число от 0.0 до 1.0 (например: 0.85), где:
0.0 — фрагменты вообще не содержат информации из эталонного ответа
1.0 — фрагменты полностью покрывают весь эталонный ответ"""
    
    response = giga.chat({"messages": [{"role": "user", "content": prompt}]})
    text = response.choices[0].message.content.strip()
    # Пытаемся извлечь число
    try:
        score = float(text.split()[0])
        return max(0.0, min(1.0, score))
    except:
        return 0.0


def evaluate_faithfulness(giga: GigaChat, answer: str, chunks: list[dict]) -> float:
    """Оценивает, насколько ответ ассистента подтверждается найденными фрагментами.
    Возвращает float от 0.0 до 1.0."""
    context_text = format_context(chunks)
    prompt = f"""Оцени, насколько ответ ассистента подтверждается информацией в приведённых фрагментах.
Ответ ассистента: {answer}

Фрагменты:
{context_text}

Верни ТОЛЬКО число от 0.0 до 1.0 (например: 0.90), где:
0.0 — ответ полностью выдуман или противоречит фрагментам
1.0 — все утверждения в ответе подтверждены фрагментами"""
    
    response = giga.chat({"messages": [{"role": "user", "content": prompt}]})
    text = response.choices[0].message.content.strip()
    try:
        score = float(text.split()[0])
        return max(0.0, min(1.0, score))
    except:
        return 0.0


def evaluate_judge(giga: GigaChat, question: str, reference: str, answer: str) -> dict:
    """LLM-as-a-judge: ставит балл 0/1/2 и объясняет одним предложением."""
    prompt = f"""Сравни ответ ассистента с эталонным ответом по смыслу.
Вопрос: {question}
Эталонный ответ: {reference}
Ответ ассистента: {answer}

Поставь балл по шкале:
- 0 — ответ отсутствует или содержит существенную ошибку
- 1 — ответ верный, но неполный
- 2 — ответ верный и полный

Верни ответ СТРОГО в формате JSON:
{{"score": <число 0/1/2>, "explanation": "<одно предложение объяснения>"}}"""
    
    response = giga.chat({"messages": [{"role": "user", "content": prompt}]})
    text = response.choices[0].message.content.strip()
    try:
        # Пытаемся распарсить JSON
        result = json.loads(text)
        return {"score": int(result.get("score", 0)), "explanation": result.get("explanation", "")}
    except:
        return {"score": 0, "explanation": "Ошибка парсинга ответа судьи"}


def run_evaluation(top_k: int, output_file: str):
    """Запускает полный прогон оценки для заданного top_k."""
    print(f"\n{'='*60}")
    print(f"Запуск оценки с top_k={top_k}")
    print(f"{'='*60}\n")
    
    idx = ChunkIndex()
    
    with open("tests/test_dataset.json", encoding="utf-8") as f:
        dataset = json.load(f)
    
    results = []
    
    with GigaChat(credentials=CREDENTIALS, scope=SCOPE, model=MODEL, verify_ssl_certs=False) as giga:
        for i, item in enumerate(dataset, 1):
            print(f"\n[{i}/{len(dataset)}] {item['question'][:60]}...")
            
            # Поиск фрагментов
            chunks = idx.search(item["question"], top_k=top_k)
            
            # Генерация ответа
            answer = ask(giga, item["question"], chunks)
            print(f"  Ответ: {answer[:80]}...")
            
            # Метрики Ragas
            time.sleep(1)  # Небольшая пауза между запросами
            context_recall = evaluate_context_recall(giga, item["question"], item["reference"], chunks)
            print(f"  Context Recall: {context_recall:.2f}")
            
            time.sleep(1)
            faithfulness = evaluate_faithfulness(giga, answer, chunks)
            print(f"  Faithfulness: {faithfulness:.2f}")
            
            time.sleep(1)
            judge = evaluate_judge(giga, item["question"], item["reference"], answer)
            print(f"  Judge: {judge['score']}/2 — {judge['explanation']}")
            
            results.append({
                "question": item["question"],
                "reference": item["reference"],
                "lab": item.get("lab", "Unknown"),
                "top_k": top_k,
                "retrieved_chunks": [
                    {"title": c["title"], "source": c["source"], "score": c["score"]}
                    for c in chunks
                ],
                "answer": answer,
                "context_recall": context_recall,
                "faithfulness": faithfulness,
                "judge_score": judge["score"],
                "judge_explanation": judge["explanation"],
            })
    
    # Сохраняем результаты
    Path(output_file).write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n✅ Результаты сохранены в {output_file}")
    
    # Выводим сводку
    avg_recall = sum(r["context_recall"] for r in results) / len(results)
    avg_faithfulness = sum(r["faithfulness"] for r in results) / len(results)
    avg_judge = sum(r["judge_score"] for r in results) / len(results)
    
    print(f"\n📊 Сводка для top_k={top_k}:")
    print(f"  Средний Context Recall: {avg_recall:.2f}")
    print(f"  Средняя Faithfulness: {avg_faithfulness:.2f}")
    print(f"  Средний балл судьи: {avg_judge:.2f}/2")


if __name__ == "__main__":
    run_evaluation(top_k=1, output_file="results_topk1.json")
    run_evaluation(top_k=3, output_file="results_topk3.json")