import os

from dotenv import load_dotenv
from gigachat import GigaChat
from gigachat.models import Chat, Messages

from retrieval import ChunkIndex

load_dotenv()  # подхватывает .env

CREDENTIALS = os.getenv("GIGACHAT_CREDENTIALS")
SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat-Max")

SYSTEM_PROMPT = (
    "Ты — ассистент по курсу тестирования ПО. "
    "Отвечай на вопрос СТРОГО на основе приведённых фрагментов материалов, "
    "можно объединять информацию из нескольких фрагментов. "
    "Если во фрагментах недостаточно информации для ответа, "
    "ответь ровно: «Информации недостаточно». Не выдумывай факты."
)


def format_context(chunks: list[dict]) -> str:
    blocks = []
    for i, c in enumerate(chunks, 1):
        blocks.append(
            f"[Фрагмент {i}] Раздел: {c['title']}\n"
            f"Источник: {c['source']}\n{c['text']}"
        )
    return "\n\n".join(blocks)


def ask(giga: GigaChat, question: str, chunks: list[dict]) -> str:
    """Прогоняет вопрос через RAG: контекст из чанков + вопрос -> ответ модели."""
    user_text = (
        "Фрагменты материалов:\n" + format_context(chunks) +
        "\n\nВопрос: " + question
    )
    chat = Chat(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
        temperature=0.0,  # фиксированные настройки генерации для обоих прогонов
    )
    response = giga.chat(chat)
    return response.choices[0].message.content


if __name__ == "__main__":
    if not CREDENTIALS:
        raise SystemExit("Не задана переменная окружения GIGACHAT_CREDENTIALS")

    idx = ChunkIndex()
    with GigaChat(credentials=CREDENTIALS, scope=SCOPE, model=MODEL, verify_ssl_certs=False) as giga:
        q = "Какие строгие критерии прохождения стресс-теста заданы для K6?"
        chunks = idx.search(q, top_k=3)

        print("=== Найденные фрагменты ===")
        for c in chunks:
            print(f"- score={c['score']} | {c['title']}")

        print("\n=== Ответ ассистента ===")
        print(ask(giga, q, chunks))