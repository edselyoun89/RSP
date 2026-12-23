# Лабораторная работа №4

## Запуск приложения в Docker

Вариант №18. Электронная библиотека и каталог книг.

В контейнере работает сервер из ЛР3. Для сборки нужен Docker с контекстом в корне RSP. Порт 8084 позволяет запускать этот пример одновременно с итоговой версией.

[Описание работы](ARCHITECTURE.md) | [Отчёт Word](ЛР4_Теличко_Никита_Николаевич_И-1-23.docx) | [Отчёт PDF](ЛР4_Теличко_Никита_Николаевич_И-1-23.pdf) | [Результаты](results/)

## Сборка и запуск

[Dockerfile](Dockerfile) копирует папку [lab3/app](../lab3/app/) и запускает сервер от имени appuser. Файл [Dockerfile.dockerignore](Dockerfile.dockerignore) исключает служебные папки и настройки.

Из корня репозитория выполните

```powershell
docker build -f lab4/Dockerfile -t rsp-library-api:lab4 .
docker run -d --name rsp-lab4 -p 127.0.0.1:8084:8080 rsp-library-api:lab4
```

## Проверка

```powershell
curl.exe http://127.0.0.1:8084/api/v1/health
docker inspect --format='{{.State.Health.Status}}' rsp-lab4
```

После первой проверки Docker ожидается состояние healthy. Остановить и удалить учебный контейнер можно командами `docker stop rsp-lab4` и `docker rm rsp-lab4`.
