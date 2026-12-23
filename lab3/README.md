# Лабораторная работа №3

## Каркас серверного приложения на Python

Вариант №18. Электронная библиотека и каталог книг.

В этой работе сервер отвечает на запросы `GET /health` и `GET /api/v1/health`. Оба адреса вызывают один метод сервиса. Для запуска достаточно Python 3.10 или новее.

[Описание работы](ARCHITECTURE.md) | [Отчёт Word](ЛР3_Теличко_Никита_Николаевич_И-1-23.docx) | [Отчёт PDF](ЛР3_Теличко_Никита_Николаевич_И-1-23.pdf) | [Результаты](results/)

## Структура

```text
lab3/
├── app/
│   ├── main.py                         # точка входа и HTTP-сервер
│   └── internal/
│       ├── config/settings.py          # загрузка .env и типизированные настройки
│       ├── controller/health.py        # HTTP-контроллер health-check
│       ├── domain/models.py             # модели домена и ответа
│       ├── repository/health_repository.py # источник технического состояния
│       └── service/health_service.py    # сценарий проверки здоровья
├── tests/test_health.py                 # автоматические проверки сервиса и HTTP
├── .env.example                         # шаблон конфигурации
├── .gitignore                           # исключает .env и служебные файлы
├── openapi.yaml                         # контракт health endpoint
├── ARCHITECTURE.md                      # описание слоёв и контрольные вопросы
└── pyproject.toml
```

## Запуск

1. Установить Python 3.10 или новее.
2. При необходимости изменить локальный `.env` по шаблону `.env.example`.
3. Запустить из каталога `lab3`.

```powershell
python -m app.main
```

Эта команда занимает текущий терминал и оставляет сервер запущенным. Не закрывайте это окно и не нажимайте `Ctrl+C` до завершения проверки. Для запроса откройте **второе** окно PowerShell в том же каталоге.

Проверить ответ:

```powershell
curl.exe http://127.0.0.1:8080/api/v1/health
```

В Windows команда `curl` иногда является псевдонимом PowerShell для `Invoke-WebRequest`; вариант `curl.exe` явно запускает настоящий curl. Если сервер был остановлен, сначала снова выполните `python -m app.main`.

Ожидаемый ответ сервера

```json
{
  "status": "pass",
  "app_name": "Library API",
  "version": "1.0.0",
  "environment": "development"
}
```

## Проверка

```powershell
python -m unittest discover -s tests -v
```


Если порт 8080 занят, перед запуском укажите `$env:HTTP_PORT = 8083` и используйте этот же порт в адресе запроса.
