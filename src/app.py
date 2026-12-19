"""Веб-интерфейс проверки RAG-ассистента (лабораторная №4)."""
import json
import os
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from gigachat import GigaChat

from evaluation import evaluate_context_recall, evaluate_faithfulness, evaluate_judge
from rag import ask
from retrieval import ChunkIndex

load_dotenv()

BASE = Path(__file__).resolve().parents[1]  # корень проекта

st.set_page_config(page_title="RAG-ассистент: проверка", layout="wide")


# ---------- Ресурсы (создаются один раз) ----------
@st.cache_resource
def get_index():
    return ChunkIndex(path=str(BASE / "chunks.json"))


@st.cache_resource
def get_giga():
    return GigaChat(
        credentials=os.getenv("GIGACHAT_CREDENTIALS"),
        scope=os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
        model=os.getenv("GIGACHAT_MODEL", "GigaChat-3-Ultra"),
        verify_ssl_certs=False,
    )


@st.cache_data
def load_dataset():
    return json.loads((BASE / "tests/test_dataset.json").read_text(encoding="utf-8"))


# ---------- Пайплайн одного вопроса ----------
def safe_call(fn, *args):
    """Возвращает (значение, ошибка): оценка не должна ронять интерфейс."""
    try:
        return fn(*args), None
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"


def run_single(question: str, reference: str, top_k: int) -> dict:
    idx, giga = get_index(), get_giga()
    res = {"question": question, "reference": reference, "top_k": top_k}

    chunks = idx.search(question, top_k=top_k)
    res["retrieved_chunks"] = chunks

    answer, err = safe_call(ask, giga, question, chunks)
    res["answer"] = answer or ""
    res["answer_error"] = err

    if reference:
        cr, cr_err = safe_call(evaluate_context_recall, giga, question, reference, chunks)
        res["context_recall"], res["context_recall_error"] = cr, cr_err
        time.sleep(0.5)
    if answer:
        fa, fa_err = safe_call(evaluate_faithfulness, giga, answer, chunks)
        res["faithfulness"], res["faithfulness_error"] = fa, fa_err
        time.sleep(0.5)
    if reference and answer:
        judge, j_err = safe_call(evaluate_judge, giga, question, reference, answer)
        if judge:
            res["judge_score"] = judge["score"]
            res["judge_explanation"] = judge["explanation"]
        else:
            res["judge_error"] = j_err
    return res


# ---------- Отрисовка карточки результата ----------
def render_result(res: dict):
    st.markdown(f"**Вопрос:** {res['question']}")

    m1, m2, m3 = st.columns(3)
    cr, cr_err = res.get("context_recall"), res.get("context_recall_error")
    with m1:
        st.metric("Context Recall", f"{cr:.2f}" if cr is not None else "—")
        if cr_err:
            st.error(cr_err)
        elif cr is None:
            st.caption("нет эталона")
    fa, fa_err = res.get("faithfulness"), res.get("faithfulness_error")
    with m2:
        st.metric("Faithfulness", f"{fa:.2f}" if fa is not None else "—")
        if fa_err:
            st.error(fa_err)
    js, j_err = res.get("judge_score"), res.get("judge_error")
    with m3:
        st.metric("Судья", f"{js}/2" if js is not None else "—")
        if j_err:
            st.error(j_err)
        elif js is None:
            st.caption("нет эталона")

    if res.get("judge_explanation"):
        st.info(f"**Объяснение судьи:** {res['judge_explanation']}")
    if res.get("answer_error"):
        st.error(f"Ошибка генерации ответа: {res['answer_error']}")

    if res.get("reference"):
        with st.expander("Эталон"):
            st.write(res["reference"])
    with st.expander("Ответ ассистента", expanded=True):
        st.write(res.get("answer") or "—")

    st.markdown("**Найденные фрагменты:**")
    for i, c in enumerate(res.get("retrieved_chunks", []), 1):
        with st.expander(f"{i}. {c['title']} — score {c['score']}"):
            st.markdown(f"Источник: {c['source']}")
            if c.get("text"):
                st.text(c["text"])


# ---------- Сводка по набору ----------
def render_summary(results: list[dict]):
    st.subheader("Сводка по набору")
    rows = [
        {
            "#": i,
            "вопрос": r["question"][:70] + ("…" if len(r["question"]) > 70 else ""),
            "CR": r.get("context_recall"),
            "F": r.get("faithfulness"),
            "судья": r.get("judge_score"),
        }
        for i, r in enumerate(results, 1)
    ]
    st.dataframe(rows, hide_index=True)

    crs = [r["context_recall"] for r in results if r.get("context_recall") is not None]
    fas = [r["faithfulness"] for r in results if r.get("faithfulness") is not None]
    jss = [r["judge_score"] for r in results if r.get("judge_score") is not None]
    c1, c2, c3 = st.columns(3)
    c1.metric("Средний Context Recall", f"{sum(crs) / len(crs):.2f}" if crs else "—")
    c2.metric("Средняя Faithfulness", f"{sum(fas) / len(fas):.2f}" if fas else "—")
    c3.metric("Средний балл судьи", f"{sum(jss) / len(jss):.2f}/2" if jss else "—")


def pick_result(results: list[dict], key: str):
    opts = [f"{i + 1}. {r['question'][:60]}…" for i, r in enumerate(results)]
    sel = st.selectbox("Открыть результат вопроса", opts, key=key)
    render_result(results[opts.index(sel)])


# ---------- Интерфейс ----------
st.title("🧪 Проверка RAG-ассистента (лабораторная №4)")

mode = st.sidebar.radio(
    "Режим проверки",
    ["Вопрос из набора", "Свой вопрос", "Весь набор", "Сохранённые прогоны"],
)
top_k = st.sidebar.radio("top_k", [1, 3])
dataset = load_dataset()

if mode == "Вопрос из набора":
    labels = {q["question"]: q for q in dataset}
    q = st.selectbox("Вопрос", list(labels))
    if st.button("Запустить проверку", type="primary"):
        with st.spinner("Поиск фрагментов → генерация → оценка…"):
            st.session_state["last_single"] = run_single(q, labels[q]["reference"], top_k)
    if "last_single" in st.session_state:
        st.divider()
        render_result(st.session_state["last_single"])

elif mode == "Свой вопрос":
    q = st.text_input("Ваш вопрос")
    ref = st.text_area("Эталонный ответ (нужен для Context Recall и судьи)")
    if st.button("Запустить проверку", type="primary") and q.strip():
        with st.spinner("Поиск фрагментов → генерация → оценка…"):
            st.session_state["last_custom"] = run_single(q.strip(), ref.strip(), top_k)
    if "last_custom" in st.session_state:
        st.divider()
        render_result(st.session_state["last_custom"])

elif mode == "Весь набор":
    st.caption(f"В наборе {len(dataset)} вопросов, на каждый ~4 запроса к GigaChat — займёт несколько минут.")
    if st.button("Проверить весь набор", type="primary"):
        results = []
        bar = st.progress(0.0)
        for i, item in enumerate(dataset, 1):
            bar.progress(i / len(dataset), text=f"Вопрос {i}/{len(dataset)}: {item['question'][:50]}…")
            results.append(run_single(item["question"], item["reference"], top_k))
        bar.empty()
        st.session_state["full"] = results
    if "full" in st.session_state:
        st.divider()
        render_summary(st.session_state["full"])
        st.download_button(
            "Скачать результаты прогона (JSON)",
            json.dumps(st.session_state["full"], ensure_ascii=False, indent=2),
            file_name=f"full_run_topk{top_k}.json",
        )
        pick_result(st.session_state["full"], key="full_pick")

elif mode == "Сохранённые прогоны":
    st.caption("Просмотр файлов results_*.json из корня проекта (top_k в сайдбаре здесь не важен).")
    files = sorted(BASE.glob("results_*.json"))
    if not files:
        st.warning("Файлы results_*.json не найдены.")
    else:
        name = st.selectbox("Файл прогона", [f.name for f in files])
        data = json.loads((BASE / name).read_text(encoding="utf-8"))
        render_summary(data)
        pick_result(data, key="saved_pick")