from dataclasses import dataclass, asdict
from datetime import datetime, timezone


@dataclass
class Order:
    """One successful purchase recorded in the order log."""

    item_id: int
    title: str
    # Filled automatically with the current UTC time if not provided.
    created_at: str = ""
    # Assigned by SQLite when the row is inserted.
    id: int | None = None

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        """Convert to a plain dict so Flask can return it as JSON."""
        return asdict(self)