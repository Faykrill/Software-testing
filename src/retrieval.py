import json
import re
from rank_bm25 import BM25Okapi

# --- Лемматизация (сильно улучшает поиск по-русски) ---
try:
    import pymorphy3
    _morph = pymorphy3.MorphAnalyzer()
    def _norm(word: str) -> str:
        return _morph.parse(word)[0].normal_form
except ImportError:
    def _norm(word: str) -> str:
        return word

def tokenize(text: str) -> list[str]:
    """Нижний регистр + разбиение на слова + приведение к начальной форме."""
    words = re.findall(r"[a-zа-яё0-9]+", text.lower())
    return [_norm(w) for w in words]


class ChunkIndex:
    """Индекс BM25 по нашим чанкам."""

    def __init__(self, path: str = "chunks.json"):
        with open(path, encoding="utf-8") as f:
            self.chunks = json.load(f)
        # В индекс кладём заголовок + текст: заголовок помогает матчить тему раздела
        corpus = [tokenize(c["title"] + " " + c["text"]) for c in self.chunks]
        self.bm25 = BM25Okapi(corpus)

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [
            {**self.chunks[i], "score": round(float(scores[i]), 2)}
            for i in order[:top_k]
        ]


if __name__ == "__main__":
    idx = ChunkIndex()
    questions = [
        "Какой инструмент используется в первой лабораторной для настройки Pre-commit хука и в чём его суть?",
        "Какие строгие критерии прохождения стресс-теста заданы для K6",
    ]
    for q in questions:
        print(f"\nВОПРОС: {q}")
        for r in idx.search(q, top_k=3):
            lab = r["source"].rstrip("/").split("/")[-1]
            print(f"  score={r['score']:>6} | {lab:>19} | {r['title']}")