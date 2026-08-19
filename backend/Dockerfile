# Backend Dockerfile — runs the FastAPI app.
# For the zip-upload feature, this container needs the Docker socket mounted
# (-v /var/run/docker.sock:/var/run/docker.sock) so docker-py can build/push images.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# docker-py needs the docker CLI for some operations (login uses the CLI credential store).
# We install docker CLI so `docker login` from the backend works against the private registry.
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates docker.io \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml ./
RUN pip install --upgrade pip && pip install -e ".[dev]"

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
