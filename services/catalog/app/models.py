"""Data model for the Catalog service."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    """Represents a book stored in the catalog."""

    id: int
    title: str
    topic: str
    quantity: int
    price: float

    @classmethod
    def from_row(cls, row):
        """Create a Book instance from a sqlite3.Row."""
        return cls(
            id=row["id"],
            title=row["title"],
            topic=row["topic"],
            quantity=row["quantity"],
            price=row["price"],
        )

    def to_info(self):
        """Return the book details exposed by the info operation."""
        return {
            "title": self.title,
            "quantity": self.quantity,
            "price": self.price,
        }

    def to_summary(self):
        """Return the id and title exposed by the search operation."""
        return {
            "id": self.id,
            "title": self.title,
        }