FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

COPY app ./app
COPY gunicorn.conf.py .

EXPOSE 5000

# Gunicorn instead of the Flask development server. The config file carries the
# preload/post_fork wiring that keeps the JWT boot ID stable across workers
# while keeping database connections on the correct side of fork().
CMD ["gunicorn", "--config", "gunicorn.conf.py", "app.main:app"]
