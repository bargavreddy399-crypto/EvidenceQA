"""Activity logging helper for user audit trails."""
import json
from typing import Any

from sqlalchemy.orm import Session

from ..models import ActivityHistory


def log_activity(
    db: Session,
    user_id: int,
    action_type: str,
    description: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    entry = ActivityHistory(
        user_id=user_id,
        action_type=action_type,
        description=description,
        metadata_json=json.dumps(metadata or {}),
    )
    db.add(entry)
    db.commit()
