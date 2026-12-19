from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from . import models, services


def create_link(db: Session, long_url: str, max_retries: int = 5) -> str:
    """Создаёт запись в БД, пытаясь сгенерировать уникальный код."""
    for _ in range(max_retries):
        code = services.generate_short_code()
        link = models.Link(short_code=code, long_url=long_url)
        try:
            db.add(link)
            db.commit()
            db.refresh(link)
            return link.short_code
        except IntegrityError:
            db.rollback()
    raise RuntimeError("Не удалось сгенерировать уникальный код")


def get_link_by_code(db: Session, code: str) -> models.Link | None:
    return db.query(models.Link).filter(models.Link.short_code == code).first()