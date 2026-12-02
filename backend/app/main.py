from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.routers import (
    approvals,
    assignments,
    auth,
    availability,
    brands,
    conflicts,
    dashboard,
    employees,
    holidays,
    leaves,
    notifications,
    pods,
    processes,
    reports,
    rosters,
    working_rules,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="Enterprise Smart Roster Management System for D2C Operations (DataStraw Tech Assessment)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router_module in (
    auth,
    dashboard,
    employees,
    brands,
    processes,
    pods,
    assignments,
    working_rules,
    availability,
    leaves,
    holidays,
    rosters,
    conflicts,
    approvals,
    notifications,
    reports,
):
    app.include_router(router_module.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    db = SessionLocal()
    try:
        from app.models import Employee
        emp_count = db.query(Employee).count()
        return {"status": "healthy", "employees_count": emp_count}
    finally:
        db.close()
