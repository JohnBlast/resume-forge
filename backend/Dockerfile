FROM python:3.12-slim

WORKDIR /app

# Build tools for some Python wheels (e.g. sentence-transformers deps)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download NLI model (cross-encoder) - cached in /app/data/models
ENV TRANSFORMERS_CACHE=/app/data/models
ENV HF_HOME=/app/data/models

COPY . .
RUN mkdir -p /app/data /app/data/models
RUN chmod +x /app/entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]
