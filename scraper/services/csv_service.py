import os
import pandas as pd
from typing import List
from ..models.car import Car
from ..config.settings import Settings


class CSVService:
    def __init__(self, settings: Settings):
        self._settings = settings
        os.makedirs(self._settings.OUTPUT_DIR, exist_ok=True)

    def save_cars(self, cars: List[Car], mode: str = 'w', header: bool = True):
        if not cars:
            return

        data = [car.to_dict() for car in cars]
        df = pd.DataFrame(data)

        cols = [
            "url", "brand", "model", "body_type_am", "year",
            "engine_type_am", "engine_size", "transmission_am", "drive_am",
            "mileage", "price_usd", "price_amd", "color_am", "gas_cylinder_am"
        ]

        df = df[[col for col in cols if col in df.columns]]

        if mode == 'a' and not header:
            df.to_csv(
                self._settings.output_path_am,
                index=False,
                mode='a',
                header=False,
                encoding="utf-8-sig"
            )
        else:
            df.to_csv(
                self._settings.output_path_am,
                index=False,
                mode='w',
                header=True,
                encoding="utf-8-sig"
            )

    def append_cars(self, cars: List[Car]):
        if not cars:
            return

        data = [car.to_dict() for car in cars]
        df = pd.DataFrame(data)

        cols = [
            "url", "brand", "model", "body_type_am", "year",
            "engine_type_am", "engine_size", "transmission_am", "drive_am",
            "mileage", "price_usd", "price_amd", "color_am", "gas_cylinder_am"
        ]

        df = df[[col for col in cols if col in df.columns]]

        if os.path.exists(self._settings.output_path_am):
            df.to_csv(
                self._settings.output_path_am,
                index=False,
                mode='a',
                header=False,
                encoding="utf-8-sig"
            )
        else:
            df.to_csv(
                self._settings.output_path_am,
                index=False,
                mode='w',
                header=True,
                encoding="utf-8-sig"
            )

    def load_cars(self) -> List[Car]:
        if not os.path.exists(self._settings.output_path_am):
            return []

        df = pd.read_csv(self._settings.output_path_am, encoding="utf-8-sig")
        return [Car.from_dict(row) for _, row in df.iterrows()]

    def get_record_count(self) -> int:
        if not os.path.exists(self._settings.output_path_am):
            return 0
        df = pd.read_csv(self._settings.output_path_am, encoding="utf-8-sig")
        return len(df)

    def clear(self):
        if os.path.exists(self._settings.output_path_am):
            os.remove(self._settings.output_path_am)
        if os.path.exists(self._settings.output_path_en):
            os.remove(self._settings.output_path_en)
