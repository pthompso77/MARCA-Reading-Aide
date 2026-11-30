# ---- build: resolve dependencies with uv and fetch NLTK data ----
FROM python:3.11-slim AS build
RUN pip install --no-cache-dir uv==0.11.30
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
# dependencies first so this layer is cached until pyproject.toml/uv.lock change
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
RUN .venv/bin/python -m nltk.downloader -d /app/nltk_data punkt stopwords
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable

# ---- runtime: just the virtualenv, NLTK data and a non-root user ----
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 \
    PATH=/app/.venv/bin:$PATH \
    NLTK_DATA=/app/nltk_data
RUN useradd --create-home --uid 1000 marca
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY --from=build /app/nltk_data /app/nltk_data
USER marca
EXPOSE 5000
# apply pending database migrations, then serve
CMD ["sh", "-c", "flask --app marca db upgrade && exec gunicorn --bind 0.0.0.0:5000 --workers 2 --threads 4 --access-logfile - 'marca:create_app()'"]
