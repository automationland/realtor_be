FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DEFAULT_TIMEOUT=180
WORKDIR /srv
COPY requirements.txt requirements-dev.txt requirements-embeddings.txt ./
ARG DEV=0
ARG EMBEDDINGS=0
ARG DOCUMENT_TOOLS=0
RUN if [ "$EMBEDDINGS" = "1" ]; then \
    pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu; \
    fi
RUN if [ "$DOCUMENT_TOOLS" = "1" ]; then apt-get update \
    && apt-get install -y --no-install-recommends libreoffice-writer ocrmypdf tesseract-ocr tesseract-ocr-vie tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*; fi \
    && pip install --no-cache-dir -r $([ "$DEV" = "1" ] && echo requirements-dev.txt || echo requirements.txt)
RUN if [ "$EMBEDDINGS" = "1" ]; then pip install --no-cache-dir -r requirements-embeddings.txt; fi
COPY alembic.ini pyproject.toml ./
COPY migrations ./migrations
COPY app ./app
COPY frontend ./frontend
COPY tests ./tests
RUN useradd -m -u 1000 app && mkdir -p /data/media && chown -R app /data
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
