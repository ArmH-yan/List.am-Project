from abc import ABC, abstractmethod
from typing import List, Optional
from ..models.car import Car, ListingPage
from ..config.settings import Settings


class BaseScraper(ABC):
    def __init__(self, settings: Settings):
        self._settings = settings

    @abstractmethod
    def get_listing_page_ids(self, page: int) -> ListingPage:
        pass

    @abstractmethod
    def scrape_listing(self, post_id: int) -> Optional[Car]:
        pass

    @abstractmethod
    def scrape_listings(self, post_ids: List[int]) -> List[Car]:
        pass

    @abstractmethod
    def get_total_pages(self) -> int:
        pass

    def get_page_url(self, page: int) -> str:
        return self._settings.page_url(page)

    def get_listing_url(self, post_id: int) -> str:
        return self._settings.listing_url(post_id)
