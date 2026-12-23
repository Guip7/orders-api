from base64 import b64decode, urlsafe_b64encode
from datetime import UTC, datetime
from uuid import UUID

from app.core.exceptions import InvalidCursorError


def encode_cursor(created_at: datetime, product_id: UUID) -> str:
    key = f"{created_at.astimezone(UTC).isoformat()}|{product_id}"
    return urlsafe_b64encode(key.encode("ascii")).decode("ascii")


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = b64decode(cursor, altchars=b"-_", validate=True).decode("ascii")
        timestamp, identifier = raw.split("|")
        created_at = datetime.fromisoformat(timestamp)
        product_id = UUID(identifier)
        if created_at.tzinfo is None or encode_cursor(created_at, product_id) != cursor:
            raise InvalidCursorError
        return created_at, product_id
    except (ValueError, OverflowError) as exc:
        raise InvalidCursorError from exc
