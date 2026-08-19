import os

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

# Read the Postgres connection string from the environment.
# In CampusCloud Pro, set this as an env var on the App Service (see README).
DATABASE_URL = os.environ.get("DATABASE_URL", "")


@app.get("/")
def read_root():
    return {"message": "i am running in app service", "db_configured": bool(DATABASE_URL)}


@app.get("/db")
def db_status():
    """Quick check that the DATABASE_URL env var is wired up."""
    if not DATABASE_URL:
        return {"connected": False, "error": "DATABASE_URL env var not set"}
    # Mask the password before showing the URL.
    safe = DATABASE_URL
    if "@" in safe:
        scheme, rest = safe.split("://", 1)
        creds, host = rest.split("@", 1)
        safe = f"{scheme}://***@{host}"
    return {"connected": True, "database_url": safe}


# --- Optional: real DB access via SQLAlchemy + asyncpg ---
# Uncomment the block below and add `sqlalchemy[asyncio] asyncpg` to your
# Dockerfile's pip install line to actually query the database.

# from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
# from sqlalchemy import text
#
# # asyncpg wants postgresql+asyncpg:// scheme
# _engine_url = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://")
# engine = create_async_engine(_engine_url, pool_pre_ping=True) if _engine_url else None
#
# class Todo(BaseModel):
#     id: int
#     title: str
#
# @app.get("/todos")
# async def list_todos():
#     if engine is None:
#         return {"error": "DATABASE_URL not set"}
#     async with AsyncSession(engine) as session:
#         rows = (await session.execute(text("SELECT id, title FROM todos ORDER BY id"))).all()
#         return [Todo(id=r[0], title=r[1]) for r in rows]


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=1234)