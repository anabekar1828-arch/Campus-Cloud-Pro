FROM python:3.12-slim

WORKDIR /app

# fastapi + uvicorn (server). Uncomment the extras for real DB access:
#   "sqlalchemy[asyncio] asyncpg" — then uncomment the SQLAlchemy block in main.py
RUN pip install --no-cache-dir fastapi uvicorn

COPY main.py .

EXPOSE 1234

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "1234"]