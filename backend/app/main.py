import os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
from . import crud, schemas
from .database import get_db, engine, Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Создаём таблицы при запуске
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="URL Shortener", lifespan=lifespan)


@app.post("/api/links", response_model=schemas.LinkResponse)
def create_short_link(payload: schemas.LinkCreate, db: Session = Depends(get_db)):
    try:
        code = crud.create_link(db, str(payload.long_url))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"short_url": f"http://localhost:8000/s/{code}"}


@app.get("/s/{short_code}")
def redirect_to_long(short_code: str, db: Session = Depends(get_db)):
    link = crud.get_link_by_code(db, short_code)
    if not link:
        raise HTTPException(status_code=404, detail="Короткая ссылка не найдена")
    return RedirectResponse(url=link.long_url)