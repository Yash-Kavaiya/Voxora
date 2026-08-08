FROM python:3.12-slim AS base
WORKDIR /app
RUN pip install uv

COPY pyproject.toml .
RUN uv pip install --system -e .

COPY . .

FROM base AS api
EXPOSE 8000
CMD ["uvicorn", "voxora.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS worker
CMD ["python", "-m", "arq", "voxora.workers.worker_settings.WorkerSettings"]
