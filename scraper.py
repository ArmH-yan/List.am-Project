import cloudscraper
from bs4 import BeautifulSoup
import pandas as pd
import re
import time
import random
import os
from datetime import datetime

CATEGORY_ID = 23
BASE_URL = "https://www.list.am"
OUTPUT_DIR = "output"
OUTPUT_FILE_AM = os.path.join(OUTPUT_DIR, "list_am_cars_am.csv")
OUTPUT_FILE_EN = os.path.join(OUTPUT_DIR, "list_am_cars_en.csv")

AMD_TO_USD_RATE = 385

TRANSLATIONS = {
    "brand": {
        "label_am": "Մակնիշ",
        "label_en": "Brand"
    },
    "model": {
        "label_am": "Մոդել",
        "label_en": "Model"
    },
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
        "label_am": "Թափքի տեսակ",
        "label_en": "Body Type"
    },
    "engine_type": {
        "Բենզին": "Petrol",
        "Դիզել": "Diesel",
        "Էլեկտրո": "Electric",
        "Հիբրիդ": "Hybrid",
        "Գազ": "Gas",
        "Գործարանային գազ": "Factory Gas",
        "label_am": "Շարժիչ",
        "label_en": "Engine Type"
    },
    "transmission": {
        "Մեխանիկական": "Manual",
        "Ավտոմատ": "Automatic",
        "Ռոբոտիզացված": "Robotic",
        "label_am": "Փոխանցման տուփ",
        "label_en": "Transmission"
    },
    "drive": {
        "Առջևի": "Front-wheel",
        "Ետևի": "Rear-wheel",
        "Լիաքարշակ": "All-wheel (AWD)",
        "label_am": "Քարշակ",
        "label_en": "Drive Type"
    },
    "gas_cylinder": {
        "Տեղադրված": "Installed",
        "Չտեղադրված": "Not Installed",
        "label_am": "Գազի սարքավորումներ",
        "label_en": "Gas Cylinder"
    }
}

COLOR_TRANSLATIONS = {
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
}


def translate_body_type(value):
    return TRANSLATIONS["body_type"].get(value, value)


def translate_engine_type(value):
    return TRANSLATIONS["engine_type"].get(value, value)


def translate_transmission(value):
    return TRANSLATIONS["transmission"].get(value, value)


def translate_drive(value):
    return TRANSLATIONS["drive"].get(value, value)


def translate_gas_cylinder(value):
    return TRANSLATIONS["gas_cylinder"].get(value, value)


def translate_color(value):
    return COLOR_TRANSLATIONS.get(value, value)


def calculate_price_usd(price_usd, price_amd):
    try:
        usd_val = float(re.sub(r'[^\d.]', '', str(price_usd))) if price_usd else 0
        amd_val = float(re.sub(r'[^\d.]', '', str(price_amd))) if price_amd else 0
        
        if usd_val > 100000 and amd_val > 0:
            usd_val = amd_val / AMD_TO_USD_RATE
        elif usd_val == amd_val and amd_val > 100000:
            usd_val = amd_val / AMD_TO_USD_RATE
        return round(usd_val, 2) if usd_val > 0 else ""
    except:
        return price_usd


scraper = cloudscraper.create_scraper(
    browser={
        'browser': 'chrome',
        'platform': 'windows',
        'desktop': True,
        'mobile': False
    },
    delay=10,
    captcha={'provider': 'none'}
)


def fetch(url, timeout=30):
    resp = scraper.get(url, timeout=timeout)
    return resp


def get_post_ids_from_category_page(page=1):
    url = f"{BASE_URL}/category/{CATEGORY_ID}" if page == 1 else f"{BASE_URL}/category/{CATEGORY_ID}/{page}"
    post_ids = []
    try:
        resp = fetch(url, timeout=60)
        if resp.status_code != 200:
            print(f"Failed to fetch category page {page}: {resp.status_code}")
            return []
        soup = BeautifulSoup(resp.text, "lxml")
        scripts = soup.find_all("script")
        for script in scripts:
            if script.string and "post_data" in script.string:
                match = re.search(r'"post_data"\s*:\s*\[(.*?)\]', script.string, re.DOTALL)
                if match:
                    try:
                        items = re.findall(r'"post_id"\s*:\s*(\d+)', match.group(1))
                        post_ids.extend([int(x) for x in items])
                    except Exception:
                        pass
        if not post_ids:
            items = soup.find_all("div", class_="t")
            for item in items:
                a = item.find("a")
                if a and a.get("href"):
                    match = re.search(r'/item/(\d+)', a["href"])
                    if match:
                        post_ids.append(int(match.group(1)))
    except Exception as e:
        print(f"Error fetching category page {page}: {e}")
    return list(set(post_ids))


def scrape_listing(post_id, retries=3):
    url = f"{BASE_URL}/item/{post_id}"
    for attempt in range(retries):
        try:
            resp = fetch(url, timeout=60)
            if resp.status_code != 200:
                if resp.status_code in [403, 503]:
                    time.sleep(random.uniform(10, 20))
                    continue
                return None
            return parse_listing_page(resp.text, post_id, url)
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(random.uniform(5, 10))
            else:
                print(f"Failed to scrape {post_id} after {retries} attempts: {e}")
                return None
    return None


def parse_listing_page(html, post_id, url):
    soup = BeautifulSoup(html, "lxml")
    data = {
        "post_id": post_id,
        "url": url,
        "brand": "",
        "model": "",
        "body_type_am": "",
        "body_type_en": "",
        "year": "",
        "engine_type_am": "",
        "engine_type_en": "",
        "engine_size": "",
        "transmission_am": "",
        "transmission_en": "",
        "drive_am": "",
        "drive_en": "",
        "mileage": "",
        "price_usd": "",
        "price_amd": "",
        "color_am": "",
        "color_en": "",
        "gas_cylinder_am": "",
        "gas_cylinder_en": "",
        "title": "",
    }
    title_tag = soup.find("h1", itemprop="name")
    if title_tag:
        data["title"] = title_tag.get_text(strip=True)
    price_tag = soup.find("span", itemprop="price")
    if price_tag:
        data["price_usd"] = price_tag.get("content", "")
        if not data["price_usd"]:
            text = price_tag.get_text(strip=True, separator=" ")
            match = re.search(r'[\d,]+', text)
            if match:
                data["price_usd"] = match.group(0).replace(',', '')
    xprice = soup.find("span", class_="xprice")
    if xprice:
        spans = xprice.find_all("span")
        for span in spans:
            text = span.get_text(strip=True)
            if "֏" in text:
                data["price_amd"] = re.sub(r'[^\d]', '', text)
    
    data["price_usd"] = calculate_price_usd(data["price_usd"], data["price_amd"])
    
    attr_sections = soup.find_all("div", class_="attr g new")
    for section in attr_sections:
        attrs = section.find_all("div", class_="at2")
        for attr in attrs:
            label_p = attr.find_all("p")
            if len(label_p) >= 2:
                value = label_p[0].get_text(strip=True)
                label = label_p[1].get_text(strip=True)
                if "Մակնիշ" in label or "Make" in label:
                    data["brand"] = value
                elif "Մոդել" in label or "Model" in label:
                    data["model"] = value
                elif "Թափքի տեսակ" in label or "Body type" in label:
                    data["body_type_am"] = value
                    data["body_type_en"] = translate_body_type(value)
                elif "Տարի" in label or "Year" in label:
                    data["year"] = value
                elif "Շարժիչ" in label and "ծավալ" not in label:
                    data["engine_type_am"] = value
                    data["engine_type_en"] = translate_engine_type(value)
                elif "Շարժիչի ծավալ" in label or "Engine size" in label:
                    data["engine_size"] = value
                elif "Փոխանցման տուփ" in label or "Transmission" in label:
                    data["transmission_am"] = value
                    data["transmission_en"] = translate_transmission(value)
                elif "Քարշակ" in label or "Drive" in label:
                    data["drive_am"] = value
                    data["drive_en"] = translate_drive(value)
                elif "Վազք" in label or "Mileage" in label or " mileage" in label:
                    data["mileage"] = value
                elif "Գույն" in label or "Color" in label:
                    data["color_am"] = value
                    data["color_en"] = translate_color(value)
                elif "Գազի սարքավորումներ" in label:
                    data["gas_cylinder_am"] = value
                    data["gas_cylinder_en"] = translate_gas_cylinder(value)
    return data


def get_total_pages():
    url = f"{BASE_URL}/category/{CATEGORY_ID}"
    try:
        resp = fetch(url, timeout=60)
        if resp.status_code == 200:
            scripts = resp.text
            match = re.search(r'"total_rows"\s*:\s*(\d+)', scripts)
            if match:
                total = int(match.group(1))
                return (total // 50) + 2
            match = re.search(r'(\d+)\s*հայտարարութ', scripts)
            if match:
                total = int(match.group(1))
                return (total // 50) + 2
    except Exception as e:
        print(f"Error getting total pages: {e}")
    return 707


def save_to_csv(df, filepath, columns_am, columns_en):
    df_am = df[columns_am].copy()
    df_am.to_csv(filepath, index=False, encoding="utf-8-sig")
    print(f" Armenian saved: {filepath}")
    
    df_en = df[columns_en].copy()
    rename_map_en = {col_am: col_en for col_am, col_en in zip(columns_am, columns_en)}
    df_en = df_en.rename(columns=rename_map_en)
    filepath_en = filepath.replace("_am.csv", "_en.csv")
    df_en.to_csv(filepath_en, index=False, encoding="utf-8-sig")
    print(f" English saved: {filepath_en}")


def scrape_with_progress(max_pages=5, delay=2):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    total_pages = get_total_pages()
    print(f"Total estimated pages: {total_pages}")
    print(f"Will scrape up to {max_pages} pages (or all if max_pages=0)")
    print("-" * 50)
    all_data = []
    pages_to_scrape = total_pages if max_pages == 0 else min(max_pages, total_pages)
    
    for page in range(1, pages_to_scrape + 1):
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Scraping category page {page}/{pages_to_scrape}...")
        post_ids = get_post_ids_from_category_page(page)
        if not post_ids:
            print(f"  No listings found on page {page}, trying next...")
            if page >= 3:
                print("  Stopping - no listings found on consecutive pages.")
                break
            continue
        print(f"  Found {len(post_ids)} listings on page {page}")
        
        for i, post_id in enumerate(post_ids):
            print(f"  [{i+1}/{len(post_ids)}] Scraping item {post_id}...", end="\r")
            data = scrape_listing(post_id)
            if data:
                all_data.append(data)
            time.sleep(random.uniform(delay * 0.5, delay * 1.5))
        
        print(f"  Total scraped so far: {len(all_data)}")
        time.sleep(random.uniform(delay, delay * 2))
    
    df = pd.DataFrame(all_data)
    if not df.empty:
        df = df.drop_duplicates(subset=["post_id"])
    
    print(f"\n{'='*50}")
    print(f"Scraping complete! Total records: {len(df)}")
    
    columns_am = [
        "post_id", "url", "brand", "model", "body_type_am", "year",
        "engine_type_am", "engine_size", "transmission_am", "drive_am",
        "mileage", "price_usd", "price_amd", "color_am", "gas_cylinder_am", "title"
    ]
    columns_en = [
        "post_id", "url", "brand", "model", "body_type_en", "year",
        "engine_type_en", "engine_size", "transmission_en", "drive_en",
        "mileage", "price_usd", "price_amd", "color_en", "gas_cylinder_en", "title"
    ]
    
    save_to_csv(df, OUTPUT_FILE_AM, columns_am, columns_en)
    
    return df


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Scrape list.am category 23 (Cars)")
    parser.add_argument("--pages", type=int, default=5, help="Number of category pages to scrape (0=all)")
    parser.add_argument("--delay", type=float, default=2.0, help="Delay between requests in seconds")
    args = parser.parse_args()
    scrape_with_progress(max_pages=args.pages, delay=args.delay)
