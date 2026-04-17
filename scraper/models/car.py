from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Car:
    url: str = ""
    brand: str = ""
    model: str = ""
    body_type_am: str = ""
    body_type_en: str = ""
    year: str = ""
    engine_type_am: str = ""
    engine_type_en: str = ""
    engine_size: str = ""
    transmission_am: str = ""
    transmission_en: str = ""
    drive_am: str = ""
    drive_en: str = ""
    mileage: str = ""
    price_usd: str = ""
    price_amd: str = ""
    color_am: str = ""
    color_en: str = ""
    gas_cylinder_am: str = ""
    gas_cylinder_en: str = ""

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "brand": self.brand,
            "model": self.model,
            "body_type_am": self.body_type_am,
            "body_type_en": self.body_type_en,
            "year": self.year,
            "engine_type_am": self.engine_type_am,
            "engine_type_en": self.engine_type_en,
            "engine_size": self.engine_size,
            "transmission_am": self.transmission_am,
            "transmission_en": self.transmission_en,
            "drive_am": self.drive_am,
            "drive_en": self.drive_en,
            "mileage": self.mileage,
            "price_usd": self.price_usd,
            "price_amd": self.price_amd,
            "color_am": self.color_am,
            "color_en": self.color_en,
            "gas_cylinder_am": self.gas_cylinder_am,
            "gas_cylinder_en": self.gas_cylinder_en,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Car":
        return cls(
            url=data.get("url", ""),
            brand=data.get("brand", ""),
            model=data.get("model", ""),
            body_type_am=data.get("body_type_am", ""),
            body_type_en=data.get("body_type_en", ""),
            year=data.get("year", ""),
            engine_type_am=data.get("engine_type_am", ""),
            engine_type_en=data.get("engine_type_en", ""),
            engine_size=data.get("engine_size", ""),
            transmission_am=data.get("transmission_am", ""),
            transmission_en=data.get("transmission_en", ""),
            drive_am=data.get("drive_am", ""),
            drive_en=data.get("drive_en", ""),
            mileage=data.get("mileage", ""),
            price_usd=data.get("price_usd", ""),
            price_amd=data.get("price_amd", ""),
            color_am=data.get("color_am", ""),
            color_en=data.get("color_en", ""),
            gas_cylinder_am=data.get("gas_cylinder_am", ""),
            gas_cylinder_en=data.get("gas_cylinder_en", ""),
        )


@dataclass
class ListingPage:
    page_number: int
    post_ids: list[int] = field(default_factory=list)
    success: bool = False
    error: Optional[str] = None


@dataclass
class ScrapingStats:
    pages_scraped: int = 0
    listings_found: int = 0
    listings_scraped: int = 0
    failed_pages: list[int] = field(default_factory=list)
    success_rate: float = 0.0

    def update(self, found: int, scraped: int):
        self.listings_found += found
        self.listings_scraped += scraped
        self.pages_scraped += 1
        if self.listings_found > 0:
            self.success_rate = self.listings_scraped / self.listings_found
