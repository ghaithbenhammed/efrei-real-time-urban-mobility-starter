FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home appuser

COPY starter/ ./starter/
COPY data_pipeline/ ./data_pipeline/

USER appuser

CMD ["python", "-m", "data_pipeline.pipeline"]