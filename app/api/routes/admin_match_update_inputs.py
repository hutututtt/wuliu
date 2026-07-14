from app.schemas.match import MatchRecordUpdate


def _match_update_data(
    payload: MatchRecordUpdate,
    *,
    previous_status: str,
) -> dict:
    return payload.model_dump(exclude_unset=True)


def _match_status_change_flags(
    data: dict,
    changes: dict,
) -> tuple[bool, bool]:
    return "status" in changes, "status" in data
