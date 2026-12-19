import json
import re
from pathlib import Path

SOURCES = {
    "data/bdd.md": "https://wiki.pmifi.ru/disciplines/testing/laboratory-works/bdd",
    "data/integration.md": "https://wiki.pmifi.ru/disciplines/testing/laboratory-works/integration-testing",
    "data/load.md": "https://wiki.pmifi.ru/disciplines/testing/laboratory-works/load-testing",
}

HEADING = re.compile(r"^(#{1,4})\s+(.*)")

def chunk_markdown(text: str, source: str):
    """Каждый раздел markdown (заголовок # .. ####) = один чанк."""
    chunks, title, lines, in_code = [], "", [], False

    def flush():
        body = "\n".join(lines).strip()
        if body:
            chunks.append({"title": title, "text": body, "source": source})

    for line in text.splitlines():
        if line.strip().startswith("```"):      # входим/выходим из код-блока
            in_code = not in_code
            lines.append(line)
            continue
        m = HEADING.match(line)
        if m and not in_code:                   # новый раздел → сохраняем предыдущий
            flush()
            title = m.group(2).strip()
            lines = []
        else:
            lines.append(line)
    flush()
    return chunks

all_chunks = []
for path, url in SOURCES.items():
    all_chunks.extend(chunk_markdown(Path(path).read_text(encoding="utf-8"), url))

Path("chunks.json").write_text(
    json.dumps(all_chunks, ensure_ascii=False, indent=2), encoding="utf-8"
)

print(f"Всего чанков: {len(all_chunks)}")
for c in all_chunks:
    print(f"- [{c['source'].rstrip('/').split('/')[-1]}] {c['title']} ({len(c['text'])} симв.)")