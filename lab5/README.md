# Лабораторная работа №5

## PostgreSQL, миграции и Docker Compose

Вариант №18. Электронная библиотека и каталог книг.

Приложение подключается к PostgreSQL. При первом запуске отдельный сервис выполняет миграцию и создаёт таблицы библиотеки.

[Описание работы](ARCHITECTURE.md) | [Отчёт Word](ЛР5_Теличко_Никита_Николаевич_И-1-23.docx) | [Отчёт PDF](ЛР5_Теличко_Никита_Николаевич_И-1-23.pdf) | [Результаты](results/)

## Запуск и проверка

Команды выполняются из корня RSP. Для генерации локального файла настроек нужен Python 3.12. Пароли в Git не попадают.

```sh
python init_env.py
docker compose up --build -d
docker compose ps -a
docker compose exec db psql -U library -d library -c '\dt'
docker compose exec db psql -U library -d library -c 'SELECT version FROM schema_migrations'
curl -i http://127.0.0.1:8080/health
docker compose stop db
curl -i http://127.0.0.1:8080/health
docker compose start db
```

Состояние БД проверяется запросом `SELECT 1`. При отказе ожидается HTTP 503. Команда `docker compose down` сохраняет именованный том. Повторный запуск приложения сверяет контрольную сумму миграции.

**Только для пустой учебной базы**. Откат удаляет десять таблиц вместе с данными. Для проверки на одноразовом экземпляре остановите приложение и выполните команды по очереди.

```sh
docker compose stop app
docker compose run --rm migrate python -m app.migrate down
docker compose run --rm migrate
docker compose up -d
```

[ERD](../lab1/erd.mmd) · [Миграции](../migrations) · [Compose](../docker-compose.yml)
