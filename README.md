# Neighbor Exchange Server

Сервер API для обмена вещами между соседями. Проект учебный: авторизация и разграничение прав пользователей не реализованы.

## Запуск локально (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Сервер: http://127.0.0.1:8000  
Интерактивная документация: http://127.0.0.1:8000/docs  
Проверка состояния: http://127.0.0.1:8000/health

По умолчанию SQLite создаёт файл `neighbor_exchange.db` в рабочей папке. Другой адрес БД задаётся переменной окружения `DATABASE_URL`.

## Запуск тестов

```powershell
python -m pytest -q
```

## Запуск через Docker

```powershell
docker build -t neighbor-exchange-server .
docker run --rm -p 8000:8000 neighbor-exchange-server
```

Данные SQLite внутри контейнера хранятся в его файловой системе. Для постоянного хранения подключите volume.

## Основные API-маршруты

- `GET /items` — список объявлений; фильтры `search`, `category`, `status`.
- `POST /items` — создать объявление.
- `GET /items/{id}` — получить объявление.
- `PATCH /items/{id}` — изменить доступное объявление.
- `PATCH /items/{id}/status` — отметить завершённый обмен.
- `DELETE /items/{id}` — удалить объявление, если оно не зарезервировано.
- `POST /items/{id}/requests` — отправить заявку на обмен.
- `GET /requests` — список заявок; фильтры `item_id`, `status`.
- `PATCH /requests/{id}/status` — принять или отклонить заявку.

При принятии заявки объявление получает статус `reserved`, а остальные ожидающие заявки на него автоматически отклоняются. После фактического обмена объявление можно перевести в `exchanged`.

## GitHub Actions

- `ci.yml` запускает тесты при Pull Request и при push в `main`.
- `publish-image.yml` публикует Docker-образ в GHCR при push в `main`.
- `pages.yml` публикует статическую Swagger UI документацию из папки `docs` при изменениях в ней.

После первой публикации образ будет доступен по адресу `ghcr.io/ВАШ_GITHUB_ЛОГИН/neighbor-exchange-server:latest`. В настройках соответствующего GitHub Packages package нужно установить видимость **Public**.
