from dataclasses import dataclass, field
from typing import ClassVar
import os


@dataclass
class Settings:
    CATEGORY_ID: int = 23
    BASE_URL: str = "https://www.list.am"
    OUTPUT_DIR: str = "output"
    OUTPUT_FILE_AM: str = "list_am_cars_am.csv"
    OUTPUT_FILE_EN: str = "list_am_cars_en.csv"
    CHECKPOINT_FILE: str = "checkpoint.json"

    AMD_TO_USD_RATE: float = 385
    MILES_TO_KM: float = 1.60934

    MAX_WORKERS: int = 10
    REQUEST_DELAY_MIN: float = 0.2
    REQUEST_DELAY_MAX: float = 0.6
    REQUEST_TIMEOUT: int = 30
    MAX_RETRIES: int = 3
    RETRY_BACKOFF_BASE: float = 1.5
    RETRY_BACKOFF_MAX: float = 10.0

    MIN_LISTING_DELAY: float = 0.05
    MAX_LISTING_DELAY: float = 0.15

    ADAPTIVE_ENABLED: bool = True
    ERROR_RATE_THRESHOLD: float = 0.15
    ADAPTIVE_SLOWDOWN_FACTOR: float = 2.0

    SAVE_EVERY_N_RECORDS: int = 1000
    TOTAL_PAGES: int = 1358

    TRANSLATIONS: ClassVar[dict] = {
        "body_type": {
            "Սեդան": "Sedan",
            "Հետչբեք": "Hatchback",
            "Ամենագնաց / Քրոսսովեր": "Crossover/SUV",
            "Ունիվերսալ": "Wagon/Universal",
            "Կուպե": "Coupe",
            "Քաբրիոլետ": "Convertible",
            "Միկրո": "Micro",
            "Մինիվեն": "Minivan",
            "Պիկապ": "Pickup",
            "Ֆուրգոն": "Van",
        },
        "engine_type": {
            "Բենզին": "Petrol",
            "Դիզել": "Diesel",
            "Էլեկտրո": "Electric",
            "Հիբրիդ": "Hybrid",
            "Գազ": "Gas",
            "Գործարանային գազ": "Factory Gas",
            "այլ": "Other",
            "էլեկտրական": "Electric",
        },
        "transmission": {
            "Մեխանիկական": "Manual",
            "Ավտոմատ": "Automatic",
            "Ռոբոտիզացված": "Robotic",
        },
        "drive": {
            "Առջևի": "Front-wheel",
            "Ետևի": "Rear-wheel",
            "Լիաքարշակ": "All-wheel (AWD)",
        },
        "gas_cylinder": {
            "Տեղադրված": "Installed",
            "Չտեղադրված": "Not Installed",
        }
    }

    COLOR_TRANSLATIONS: ClassVar[dict] = {
        "Սև": "Black",
        "Սպիտակ": "White",
        "Մոխրագույն": "Gray",
        "Արծաթագույն": "Silver",
        "Կապույտ": "Blue",
        "Կանաչ": "Green",
        "Կարմիր": "Red",
        "Դեղին": "Yellow",
        "Նարնջագույն": "Orange",
        "Բեժ": "Beige",
        "Շագանակագույն": "Brown",
        "Մանուշակագույն": "Purple",
        "Վարդագույն": "Pink",
        "Ոսկեգույն": "Gold",
        "Բնական": "Natural",
        "բորդո": "Burgundy",
    }

    @property
    def output_path_am(self) -> str:
        return os.path.join(self.OUTPUT_DIR, self.OUTPUT_FILE_AM)

    @property
    def output_path_en(self) -> str:
        return os.path.join(self.OUTPUT_DIR, self.OUTPUT_FILE_EN)

    @property
    def checkpoint_path(self) -> str:
        return os.path.join(self.OUTPUT_DIR, self.CHECKPOINT_FILE)

    @property
    def category_url(self) -> str:
        return f"{self.BASE_URL}/category/{self.CATEGORY_ID}"

    def listing_url(self, post_id: int) -> str:
        return f"{self.BASE_URL}/item/{post_id}"

    def page_url(self, page: int) -> str:
        if page == 1:
            return self.category_url
        return f"{self.category_url}/{page}"
