def _normalized_processed_content(value: str | None) -> str | None:
    processed_content = (value or "").strip()
    return processed_content or None


def _processed_content_should_reprocess(
    *,
    reprocess: bool,
    processed_content: str | None,
) -> bool:
    return bool(reprocess and processed_content)
