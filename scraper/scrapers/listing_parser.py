import re
import cloudscraper
from bs4 import BeautifulSoup
from typing import Optional
from ..models.car import Car
from ..config.settings import Settings


class ListingParser:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'windows',
                'desktop': True,
                'mobile': False
            },
            delay=10,
            captcha={'provider': 'none'}
        )

    def fetch_html(self, url: str, timeout: int = 30) -> Optional[str]:
        try:
            resp = self._scraper.get(url, timeout=timeout)
            if resp.status_code == 200:
                return resp.text
        except Exception:
            pass
        return None

    def parse(self, html: str, post_id: int, url: str) -> Optional[Car]:
        soup = BeautifulSoup(html, "lxml")
        mileage_raw = ""

        car = Car()
        car.url = url

        price_tag = soup.find("span", itemprop="price")
        if price_tag:
            car.price_usd = price_tag.get("content", "")
            if not car.price_usd:
                match = re.search(r'[\d,]+', price_tag.get_text(strip=True, separator=" "))
                if match:
                    car.price_usd = match.group(0).replace(',', '')

        xprice = soup.find("span", class_="xprice")
        if xprice:
            for span in xprice.find_all("span"):
                if "֏" in span.get_text(strip=True):
                    car.price_amd = re.sub(r'[^\d]', '', span.get_text(strip=True))

        car.price_usd = self._calculate_price_usd(car.price_usd, car.price_amd)

        for section in soup.find_all("div", class_="attr g new"):
            for attr in section.find_all("div", class_="at2"):
                label_p = attr.find_all("p")
                if len(label_p) >= 2:
                    value = label_p[0].get_text(strip=True)
                    label = label_p[1].get_text(strip=True)

                    if "Մակնիշ" in label or "Make" in label:
                        car.brand = value
                    elif "Մոդել" in label or "Model" in label:
                        car.model = value
                    elif "Թափքի տեսակ" in label or "Body type" in label:
                        car.body_type_am = value
                        car.body_type_en = self._translate_body_type(value)
                    elif "Տարի" in label or "Year" in label:
                        car.year = value
                    elif "Շարժիչ" in label and "ծավալ" not in label:
                        car.engine_type_am = value
                        car.engine_type_en = self._translate_engine_type(value)
                    elif "Շարժիչի ծավալ" in label or "Engine size" in label:
                        car.engine_size = value
                    elif "Փոխանցման տուփ" in label or "Transmission" in label:
                        car.transmission_am = value
                        car.transmission_en = self._translate_transmission(value)
                    elif "Քարշակ" in label or "Drive" in label:
                        car.drive_am = value
                        car.drive_en = self._translate_drive(value)
                    elif "Վազք" in label or "Mileage" in label:
                        mileage_raw = value
                    elif "Գույն" in label or "Color" in label:
                        car.color_am = value
                        car.color_en = self._translate_color(value)
                    elif "Գազի սարքավորումներ" in label:
                        car.gas_cylinder_am = value
                        car.gas_cylinder_en = self._translate_gas_cylinder(value)

        car.mileage = self._clean_mileage(mileage_raw)
        return car

    def _calculate_price_usd(self, price_usd: str, price_amd: str) -> str:
        try:
            usd_val = float(re.sub(r'[^\d.]', '', str(price_usd))) if price_usd else 0
            amd_val = float(re.sub(r'[^\d.]', '', str(price_amd))) if price_amd else 0

            if usd_val > 100000 and amd_val > 0:
                usd_val = amd_val / self._settings.AMD_TO_USD_RATE
            elif usd_val == amd_val and amd_val > 100000:
                usd_val = amd_val / self._settings.AMD_TO_USD_RATE

            return round(usd_val, 2) if usd_val > 0 else ""
        except:
            return price_usd

    def _clean_mileage(self, mileage_text: str) -> str:
        if not mileage_text:
            return ""

        try:
            match_km = re.search(r'([\d,]+)\s*կմ', str(mileage_text))
            if match_km:
                return str(int(re.sub(r'[^\d]', '', match_km.group(1))))

            match_miles = re.search(r'([\d,]+)\s*մղոն', str(mileage_text))
            if match_miles:
                miles_val = int(re.sub(r'[^\d]', '', match_miles.group(1)))
                return str(int(miles_val * self._settings.MILES_TO_KM))

            match_only_num = re.search(r'([\d,]+)', str(mileage_text))
            if match_only_num:
                return str(int(re.sub(r'[^\d]', '', match_only_num.group(1))))

            return ""
        except:
            return ""

    def _translate_body_type(self, value: str) -> str:
        return self._settings.TRANSLATIONS.get("body_type", {}).get(value, value)

    def _translate_engine_type(self, value: str) -> str:
        return self._settings.TRANSLATIONS.get("engine_type", {}).get(value, value)

    def _translate_transmission(self, value: str) -> str:
        return self._settings.TRANSLATIONS.get("transmission", {}).get(value, value)

    def _translate_drive(self, value: str) -> str:
        return self._settings.TRANSLATIONS.get("drive", {}).get(value, value)

    def _translate_gas_cylinder(self, value: str) -> str:
        return self._settings.TRANSLATIONS.get("gas_cylinder", {}).get(value, value)

    def _translate_color(self, value: str) -> str:
        return self._settings.COLOR_TRANSLATIONS.get(value, value)
