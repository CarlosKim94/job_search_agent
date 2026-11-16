import os
from typing import Protocol
from functools import lru_cache

import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from backend.app.health import HealthService
from backend.app.profile_models import Profile
from backend.app.profile_store import PostgresProfileStore

app = FastAPI(title="Personal AI Job Search Agent API")


class ProfileStore(Protocol):
    def get(self) -> Profile | None: ...
    def put(self, profile: Profile) -> Profile: ...


@lru_cache(maxsize=1)
def get_profile_store() -> ProfileStore:
    return PostgresProfileStore.from_environment()


def get_health_service() -> HealthService:
    return HealthService()


@app.get("/health")
def health(service: HealthService = Depends(get_health_service)) -> dict[str, str]:
    if not service.is_healthy():
        raise HTTPException(status_code=503, detail="Service unavailable")
    return {"status": "healthy"}


@app.get("/profile", response_model=Profile)
def get_profile(store: ProfileStore = Depends(get_profile_store)) -> Profile:
    profile = store.get()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile has not been saved")
    return profile


@app.put("/profile", response_model=Profile)
def put_profile(profile: Profile, store: ProfileStore = Depends(get_profile_store)) -> Profile:
    return store.put(profile)


def main() -> None:
    uvicorn.run(
        "backend.app.main:app",
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("API_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
