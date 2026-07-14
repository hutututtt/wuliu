from app.schemas.message import MessageListRead, MessageRead


def _message_list_read(
    *,
    items: list[MessageRead],
    total: int,
    limit: int,
    offset: int,
) -> MessageListRead:
    return MessageListRead(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
    )
