FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

# Run MLOps training & ROC-AUC quality gate during image build
RUN python src/train.py --min-roc-auc 0.85

RUN addgroup --system mlopsuser && adduser --system --ingroup mlopsuser mlopsuser \
    && chown -R mlopsuser:mlopsuser /app
USER mlopsuser

EXPOSE 5001

HEALTHCHECK --interval=15s --timeout=5s --retries=3 --start-period=15s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5001/health')" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "2", "src.app:app"]
