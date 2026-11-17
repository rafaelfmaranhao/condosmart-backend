FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_ENV=production

WORKDIR /app

COPY requirements.txt requirements-docker.txt ./
RUN pip install --no-cache-dir -r requirements-docker.txt

RUN groupadd --gid 10001 condosmart \
    && useradd --uid 10001 --gid condosmart --create-home condosmart

COPY app/ ./app/
COPY migrations/ ./migrations/
COPY config.py run.py ./

USER condosmart

EXPOSE 5000

CMD ["gunicorn", "--bind=0.0.0.0:5000", "--workers=2", "--threads=4", "--timeout=120", "--access-logfile=-", "--access-logformat=%(t)s %(m)s %(U)s %(s)s", "--error-logfile=-", "run:app"]
