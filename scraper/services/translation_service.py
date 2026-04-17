import os
import pandas as pd
from typing import Dict
from ..config.settings import Settings


class TranslationService:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._translations = settings.TRANSLATIONS
        self._color_translations = settings.COLOR_TRANSLATIONS

    def translate_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()

        if "body_type_am" in df.columns:
            df["body_type_en"] = df["body_type_am"].map(
                lambda x: self._translate(x, self._translations.get("body_type", {}))
            )

        if "engine_type_am" in df.columns:
            df["engine_type_en"] = df["engine_type_am"].map(
                lambda x: self._translate(x, self._translations.get("engine_type", {}))
            )

        if "transmission_am" in df.columns:
            df["transmission_en"] = df["transmission_am"].map(
                lambda x: self._translate(x, self._translations.get("transmission", {}))
            )

        if "drive_am" in df.columns:
            df["drive_en"] = df["drive_am"].map(
                lambda x: self._translate(x, self._translations.get("drive", {}))
            )

        if "gas_cylinder_am" in df.columns:
            df["gas_cylinder_en"] = df["gas_cylinder_am"].map(
                lambda x: self._translate(x, self._translations.get("gas_cylinder", {}))
            )

        if "color_am" in df.columns:
            df["color_en"] = df["color_am"].map(
                lambda x: self._translate(x, self._color_translations)
            )

        return df

    def _translate(self, value: str, translation_map: Dict[str, str]) -> str:
        if pd.isna(value) or value == "":
            return ""
        return translation_map.get(str(value), str(value))

    def translate_file(self) -> int:
        if not os.path.exists(self._settings.output_path_am):
            print(f"  No Armenian CSV found to translate")
            return 0

        print(f"  Reading Armenian CSV...")
        df = pd.read_csv(self._settings.output_path_am, encoding="utf-8-sig")

        print(f"  Translating {len(df)} records...")
        df = self.translate_dataframe(df)

        df_en = df.rename(columns={
            "body_type_am": "body_type_en",
            "engine_type_am": "engine_type_en",
            "transmission_am": "transmission_en",
            "drive_am": "drive_en",
            "color_am": "color_en",
            "gas_cylinder_am": "gas_cylinder_en"
        })

        df_en.to_csv(
            self._settings.output_path_en,
            index=False,
            encoding="utf-8-sig"
        )

        print(f"  English CSV saved: {self._settings.output_path_en}")
        return len(df_en)
