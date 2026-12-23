FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Run as a normal user, not root
RUN useradd --create-home app && chown app /app
USER app

# Download the embedding model now, so the first question is fast
RUN python -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as E; E()(['warm up'])"

COPY --chown=app patch_oracle patch_oracle
COPY --chown=app chroma_db_v2 chroma_db_v2

ENV LOG_FILE=/tmp/log.jsonl
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "patch_oracle.api:app", "--host", "0.0.0.0", "--port", "8000"]
