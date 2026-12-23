FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home library
COPY app/ app/
COPY migrations/ migrations/
USER library
EXPOSE 8080
CMD ["python", "-m", "app.main"]
