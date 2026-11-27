from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.depots import router as depots_router
from app.api.manifests import router as manifests_router
from app.api.ocr import router as ocr_router
from app.api.packages import router as packages_router
from app.api.routes import router as routes_router
from app.api.stops import router as stops_router
from app.core.config import settings
from app.core.database import check_database_health

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(depots_router)
app.include_router(manifests_router)
app.include_router(packages_router)
app.include_router(stops_router)
app.include_router(routes_router)
app.include_router(ocr_router)


@app.get("/health", tags=["health"])
@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    """Report API, database, and PostGIS readiness."""
    db_status, postgis_status = check_database_health()
    return {
        "status": "ok",
        "app": settings.app_name,
        "database": db_status,
        "postgis": postgis_status,
    }
