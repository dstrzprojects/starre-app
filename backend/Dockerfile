FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y \
iputils-ping gosu netcat-traditional  \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY ./ ./
RUN DJANGO_DEBUG=1 python manage.py collectstatic --noinput
RUN adduser --disabled-password --gecos '' appuser && mkdir -p /app/media && chown -R appuser:appuser /app
EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]
