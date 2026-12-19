
# URL Shortener

Веб-приложение для сокращения URL-адресов с полной многоуровневой стратегией тестирования.

## Структура проекта

- `backend/` - FastAPI приложение (Backend)
- `frontend-streamlit/` - Streamlit UI (Frontend)
- `e2e/` - End-to-End тесты (Playwright)
- `frontend-streamlit/pacts/` - Pact-файлы для контрактного тестирования

## Технологический стек

- **Backend**: Python, FastAPI, SQLAlchemy, PostgreSQL
- **Frontend**: Streamlit
- **Тестирование**: Pytest, Pact, Playwright
- **CI/CD**: GitHub Actions

## Запуск локально

### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload