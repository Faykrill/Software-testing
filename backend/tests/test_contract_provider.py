import pytest
import subprocess
import time
import requests
import os
from pathlib import Path
from pact import Verifier


@pytest.fixture(scope="module", autouse=True)
def start_backend():
    """Запускает FastAPI сервер для верификации контракта."""
    backend_dir = Path(__file__).parent.parent
    
    # Запускаем uvicorn в фоне с TESTING=1 (использует SQLite)
    env = os.environ.copy()
    env["TESTING"] = "1"
    
    process = subprocess.Popen(
        ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd=backend_dir,
        env=env
    )
    
    # Ждём, пока сервер запустится
    for _ in range(30):
        try:
            requests.get("http://localhost:8000/docs", timeout=1)
            break
        except requests.ConnectionError:
            time.sleep(0.5)
    
    yield process
    
    # Останавливаем сервер после тестов
    process.terminate()
    process.wait()


def test_verify_contract():
    """
    Provider-тест: Backend проверяет, что соответствует контракту из pact-файла.
    """
    # Путь к pact-файлу
    pact_file = Path(__file__).parent.parent.parent / "frontend-streamlit" / "pacts" / "streamlitfrontend-fastapibackend.json"
    
    if not pact_file.exists():
        pytest.fail(f"Pact-файл не найден: {pact_file}")
    
    # Создаём верификатор
    verifier = (
        Verifier("FastAPIBackend")
        .add_source(str(pact_file.parent))
        .add_transport(url="http://localhost:8000")
    )
    
    # Верифицируем контракт
    verifier.verify()