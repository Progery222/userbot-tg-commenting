FROM python:3.14-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY backend/pyproject.toml backend/README.md /app/backend/
COPY backend/src /app/backend/src

RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir /app/backend

WORKDIR /app/backend

