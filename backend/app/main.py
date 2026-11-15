import os

import uvicorn
from fastapi import Depends, FastAPI, HTTPException

from backend.app.health import HealthService

app = FastAPI(title="Personal AI Job Search Agent API")


def get_health_service() -> HealthService:
    return HealthService()


@app.get("/health")
def health(service: HealthService = Depends(get_health_service)) -> dict[str, str]:
    if not service.is_healthy():
        raise HTTPException(status_code=503, detail="Service unavailable")
    return {"status": "healthy"}


def main() -> None:
    uvicorn.run(
        "backend.app.main:app",
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("API_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
