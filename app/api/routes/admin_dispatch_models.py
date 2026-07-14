from pydantic import BaseModel, Field


class MatchRunResult(BaseModel):
    created: int
    updated: int
    skipped: int = 0


class DispatchDedupeRead(BaseModel):
    cargo_closed: int = 0
    drivers_closed: int = 0
    matches_closed: int = 0
    matches_merged: int = 0
    stale_matches_closed: int = 0


class MatchReassignRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
    driver_available: bool = True
