import json
from collections.abc import Iterable

from fastapi.responses import Response

_MESSAGE_TRAINING_DATASET_FILENAME = "message-training.jsonl"
_MESSAGE_TRAINING_DATASET_MEDIA_TYPE = "application/x-ndjson; charset=utf-8"


def _message_training_dataset_content(samples: Iterable[tuple[str, str]]) -> str:
    return "".join(
        json.dumps({"text": text_value, "label": label}, ensure_ascii=False) + "\n"
        for text_value, label in samples
    )


def _message_training_dataset_response(content: str) -> Response:
    return Response(
        content=content,
        media_type=_MESSAGE_TRAINING_DATASET_MEDIA_TYPE,
        headers={
            "Content-Disposition": (
                f'attachment; filename="{_MESSAGE_TRAINING_DATASET_FILENAME}"'
            )
        },
    )
