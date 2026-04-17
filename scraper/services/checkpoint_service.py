import json
import os
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
from ..config.settings import Settings


@dataclass
class Checkpoint:
    last_page: int = 0
    total_records: int = 0
    failed_pages: list[int] = field(default_factory=list)
    timestamp: str = ""
    pages_scraped: int = 0
    listings_found: int = 0
    listings_scraped: int = 0
    success_rate: float = 0.0

    def to_dict(self) -> dict:
        return {
            "last_page": self.last_page,
            "total_records": self.total_records,
            "failed_pages": self.failed_pages,
            "timestamp": self.timestamp,
            "stats": {
                "pages_scraped": self.pages_scraped,
                "listings_found": self.listings_found,
                "listings_scraped": self.listings_scraped,
                "success_rate": round(self.success_rate, 3)
            }
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Checkpoint":
        stats = data.get("stats", {})
        return cls(
            last_page=data.get("last_page", 0),
            total_records=data.get("total_records", 0),
            failed_pages=data.get("failed_pages", []),
            timestamp=data.get("timestamp", ""),
            pages_scraped=stats.get("pages_scraped", 0),
            listings_found=stats.get("listings_found", 0),
            listings_scraped=stats.get("listings_scraped", 0),
            success_rate=stats.get("success_rate", 0.0)
        )


class CheckpointService:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._checkpoint = Checkpoint()

    @property
    def checkpoint(self) -> Checkpoint:
        return self._checkpoint

    def load(self) -> Optional[Checkpoint]:
        if os.path.exists(self._settings.checkpoint_path):
            with open(self._settings.checkpoint_path, 'r') as f:
                data = json.load(f)
                self._checkpoint = Checkpoint.from_dict(data)
                return self._checkpoint
        return None

    def save(self, page: int, records_count: int,
             pages_scraped: int, listings_found: int,
             listings_scraped: int, failed_pages: list[int]):
        self._checkpoint.last_page = page
        self._checkpoint.total_records = records_count
        self._checkpoint.failed_pages = failed_pages
        self._checkpoint.timestamp = datetime.now().isoformat()
        self._checkpoint.pages_scraped = pages_scraped
        self._checkpoint.listings_found = listings_found
        self._checkpoint.listings_scraped = listings_scraped

        if listings_found > 0:
            self._checkpoint.success_rate = listings_scraped / listings_found

        with open(self._settings.checkpoint_path, 'w') as f:
            json.dump(self._checkpoint.to_dict(), f, indent=2)

    def add_failed_page(self, page: int):
        if page not in self._checkpoint.failed_pages:
            self._checkpoint.failed_pages.append(page)

    def clear(self):
        if os.path.exists(self._settings.checkpoint_path):
            os.remove(self._settings.checkpoint_path)
        self._checkpoint = Checkpoint()

    def get_next_page(self) -> int:
        return self._checkpoint.last_page + 1

    def get_failed_pages(self) -> list[int]:
        return self._checkpoint.failed_pages.copy()

    def has_checkpoint(self) -> bool:
        return os.path.exists(self._settings.checkpoint_path)
