from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import ExchangeRequest, Item
from app.schemas import (
    ExchangeRequestCreate,
    ExchangeRequestRead,
    ExchangeRequestStatusUpdate,
    ItemCreate,
    ItemRead,
    ItemStatusUpdate,
    ItemUpdate,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Neighbor Exchange API",
    description="API для обмена вещами между соседями.",
    version="1.0.0",
    lifespan=lifespan,
)

# Фронтенд будет размещён на отдельном домене GitHub Pages.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DbSession = Annotated[Session, Depends(get_db)]


@app.get("/health", tags=["Служебное"])
def health_check():
    return {"status": "ok"}


@app.get("/items", response_model=list[ItemRead], tags=["Объявления"])
def list_items(
    db: DbSession,
    search: str | None = Query(default=None, min_length=1, max_length=120),
    category: str | None = Query(default=None, min_length=1, max_length=50),
    item_status: str | None = Query(default=None, alias="status", pattern="^(available|reserved|exchanged)$"),
):
    query = select(Item)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(or_(Item.title.ilike(pattern), Item.description.ilike(pattern)))
    if category:
        query = query.where(Item.category.ilike(category.strip()))
    if item_status:
        query = query.where(Item.status == item_status)
    return db.scalars(query.order_by(Item.created_at.desc())).all()


@app.post("/items", response_model=ItemRead, status_code=status.HTTP_201_CREATED, tags=["Объявления"])
def create_item(payload: ItemCreate, db: DbSession):
    item = Item(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.get("/items/{item_id}", response_model=ItemRead, tags=["Объявления"])
def get_item(item_id: int, db: DbSession):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    return item


@app.patch("/items/{item_id}", response_model=ItemRead, tags=["Объявления"])
def update_item(item_id: int, payload: ItemUpdate, db: DbSession):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    if item.status != "available":
        raise HTTPException(status_code=409, detail="Изменять можно только доступное объявление")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@app.patch("/items/{item_id}/status", response_model=ItemRead, tags=["Объявления"])
def update_item_status(item_id: int, payload: ItemStatusUpdate, db: DbSession):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    if item.status != "reserved":
        raise HTTPException(status_code=409, detail="Завершить можно только согласованный обмен")
    item.status = payload.status
    db.commit()
    db.refresh(item)
    return item


@app.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Объявления"])
def delete_item(item_id: int, db: DbSession):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    if item.status == "reserved":
        raise HTTPException(status_code=409, detail="Нельзя удалить объявление с согласованным обменом")
    db.delete(item)
    db.commit()
    return None


@app.post(
    "/items/{item_id}/requests",
    response_model=ExchangeRequestRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Заявки на обмен"],
)
def create_exchange_request(item_id: int, payload: ExchangeRequestCreate, db: DbSession):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    if item.status != "available":
        raise HTTPException(status_code=409, detail="Вещь сейчас недоступна для обмена")
    if item.owner_name.casefold() == payload.requester_name.casefold():
        raise HTTPException(status_code=400, detail="Нельзя отправить заявку на собственное объявление")

    exchange_request = ExchangeRequest(item_id=item_id, **payload.model_dump())
    db.add(exchange_request)
    db.commit()
    db.refresh(exchange_request)
    return exchange_request


@app.get("/requests", response_model=list[ExchangeRequestRead], tags=["Заявки на обмен"])
def list_exchange_requests(
    db: DbSession,
    item_id: int | None = Query(default=None, ge=1),
    request_status: str | None = Query(default=None, alias="status", pattern="^(pending|accepted|rejected)$"),
):
    query = select(ExchangeRequest)
    if item_id is not None:
        query = query.where(ExchangeRequest.item_id == item_id)
    if request_status:
        query = query.where(ExchangeRequest.status == request_status)
    return db.scalars(query.order_by(ExchangeRequest.created_at.desc())).all()


@app.patch("/requests/{request_id}/status", response_model=ExchangeRequestRead, tags=["Заявки на обмен"])
def update_request_status(request_id: int, payload: ExchangeRequestStatusUpdate, db: DbSession):
    exchange_request = db.get(ExchangeRequest, request_id)
    if exchange_request is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    if exchange_request.status != "pending":
        raise HTTPException(status_code=409, detail="Решение по этой заявке уже принято")

    item = db.get(Item, exchange_request.item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    if payload.status == "accepted":
        if item.status != "available":
            raise HTTPException(status_code=409, detail="Вещь уже недоступна для обмена")
        exchange_request.status = "accepted"
        item.status = "reserved"
        # После согласия остальные ожидающие заявки автоматически отклоняются.
        other_requests = db.scalars(
            select(ExchangeRequest).where(
                ExchangeRequest.item_id == item.id,
                ExchangeRequest.id != exchange_request.id,
                ExchangeRequest.status == "pending",
            )
        ).all()
        for other_request in other_requests:
            other_request.status = "rejected"
    else:
        exchange_request.status = "rejected"

    db.commit()
    db.refresh(exchange_request)
    return exchange_request
