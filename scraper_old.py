import cloudscraper
from bs4 import BeautifulSoup
import pandas as pd
import re
import time
import random
import os
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

CATEGORY_ID = 23
BASE_URL = "https://www.list.am"
OUTPUT_DIR = "output"
OUTPUT_FILE_AM = os.path.join(OUTPUT_DIR, "list_am_cars_am.csv")
OUTPUT_FILE_EN = os.path.join(OUTPUT_DIR, "list_am_cars_en.csv")
CHECKPOINT_FILE = os.path.join(OUTPUT_DIR, "checkpoint.json")

AMD_TO_USD_RATE = 385
MILES_TO_KM = 1.60934
SAVE_EVERY_N_PAGES = 10
REQUEST_DELAY = 0.05

TRANSLATIONS = {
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
    "բորդո": "Burgundy",
}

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


def clean_mileage(mileage_text):
    if not mileage_text:
        return ""
    try:
        match_km = re.search(r'([\d,]+)\s*կմ', str(mileage_text))
        if match_km:
            return int(re.sub(r'[^\d]', '', match_km.group(1)))
        match_miles = re.search(r'([\d,]+)\s*մղոն', str(mileage_text))
        if match_miles:
            miles_val = int(re.sub(r'[^\d]', '', match_miles.group(1)))
            return int(miles_val * MILES_TO_KM)
        match_only_num = re.search(r'([\d,]+)', str(mileage_text))
        if match_only_num:
            return int(re.sub(r'[^\d]', '', match_only_num.group(1)))
        return ""
    except:
        return ""


def fetch_page(url, timeout=30):
    try:
        return scraper.get(url, timeout=timeout)
    except:
        return None


def get_post_ids_from_category_page(page=1):
    url = f"{BASE_URL}/category/{CATEGORY_ID}" if page == 1 else f"{BASE_URL}/category/{CATEGORY_ID}/{page}"
    post_ids = []
    try:
        resp = fetch_page(url, timeout=30)
        if not resp or resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.text, "lxml")
        for script in soup.find_all("script"):
            if script.string and "post_data" in script.string:
                match = re.search(r'"post_data"\s*:\s*\[(.*?)\]', script.string, re.DOTALL)
                if match:
                    items = re.findall(r'"post_id"\s*:\s*(\d+)', match.group(1))
                    post_ids.extend([int(x) for x in items])
        if not post_ids:
            for item in soup.find_all("div", class_="t"):
                a = item.find("a")
                if a and a.get("href"):
                    match = re.search(r'/item/(\d+)', a["href"])
                    if match:
                        post_ids.append(int(match.group(1)))
    except:
        pass
    return list(set(post_ids))


def scrape_listing(post_id):
    url = f"{BASE_URL}/item/{post_id}"
    try:
        resp = fetch_page(url, timeout=30)
        if not resp or resp.status_code != 200:
            return None
        return parse_listing_page(resp.text, post_id, url)
    except:
        return None


def parse_listing_page(html, post_id, url):
    soup = BeautifulSoup(html, "lxml")
    mileage_raw = ""
    data = {
        "url": url,
        "brand": "", "model": "", "body_type_am": "", "body_type_en": "",
        "year": "", "engine_type_am": "", "engine_type_en": "", "engine_size": "",
        "transmission_am": "", "transmission_en": "", "drive_am": "", "drive_en": "",
        "mileage": "", "price_usd": "", "price_amd": "", "color_am": "",
        "color_en": "", "gas_cylinder_am": "", "gas_cylinder_en": "",
    }
    price_tag = soup.find("span", itemprop="price")
    if price_tag:
        data["price_usd"] = price_tag.get("content", "")
        if not data["price_usd"]:
            match = re.search(r'[\d,]+', price_tag.get_text(strip=True, separator=" "))
            if match:
                data["price_usd"] = match.group(0).replace(',', '')
    xprice = soup.find("span", class_="xprice")
    if xprice:
        for span in xprice.find_all("span"):
            if "֏" in span.get_text(strip=True):
                data["price_amd"] = re.sub(r'[^\d]', '', span.get_text(strip=True))
    data["price_usd"] = calculate_price_usd(data["price_usd"], data["price_amd"])
    
    for section in soup.find_all("div", class_="attr g new"):
        for attr in section.find_all("div", class_="at2"):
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
                elif "Վազք" in label or "Mileage" in label:
                    mileage_raw = value
                elif "Գույն" in label or "Color" in label:
                    data["color_am"] = value
                    data["color_en"] = translate_color(value)
                elif "Գազի սարքավորումներ" in label:
                    data["gas_cylinder_am"] = value
                    data["gas_cylinder_en"] = translate_gas_cylinder(value)
    data["mileage"] = clean_mileage(mileage_raw)
    return data


def save_checkpoint(page):
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump({"last_page": page, "timestamp": datetime.now().isoformat()}, f)


def save_armenian_csv(df, filepath):
    cols = ["url", "brand", "model", "body_type_am", "year", "engine_type_am", "engine_size",
            "transmission_am", "drive_am", "mileage", "price_usd", "price_amd",
            "color_am", "gas_cylinder_am"]
    df[cols].to_csv(filepath, index=False, encoding="utf-8-sig")
    print(f"  Saved: {filepath} ({len(df)} records)")


def generate_english_csv(am_filepath, en_filepath):
    print(f"\nGenerating English CSV...")
    df = pd.read_csv(am_filepath, encoding="utf-8-sig")
    df = df.rename(columns={
        "body_type_am": "body_type_en", "engine_type_am": "engine_type_en",
        "transmission_am": "transmission_en", "drive_am": "drive_en",
        "color_am": "color_en", "gas_cylinder_am": "gas_cylinder_en"
    })
    df.to_csv(en_filepath, index=False, encoding="utf-8-sig")
    print(f"  English saved: {en_filepath} ({len(df)} records)")


def scrape_page_parallel(post_ids, workers=10):
    results = []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(scrape_listing, pid): pid for pid in post_ids}
        for future in as_completed(futures):
            result = future.result()
            if result:
                results.append(result)
            time.sleep(REQUEST_DELAY)
    return results


def scrape_with_progress(start_page=1, delay=0.05, max_workers=10):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    all_data = []
    
    if os.path.exists(OUTPUT_FILE_AM):
        existing = pd.read_csv(OUTPUT_FILE_AM, encoding="utf-8-sig")
        all_data = existing.to_dict('records')
        print(f"Loaded {len(all_data)} existing records")
        
        if os.path.exists(CHECKPOINT_FILE):
            with open(CHECKPOINT_FILE, 'r') as f:
                cp = json.load(f)
            start_page = cp.get("last_page", 0) + 1
            print(f"Resuming from page {start_page}")
    
    total_pages = 1358
    print(f"Total pages: {total_pages}")
    print(f"Starting from page {start_page}")
    print(f"Threads: {max_workers}, Delay: {delay}s")
    print("-" * 50)
    
    pages_since_save = 0
    
    for page in range(start_page, total_pages + 1):
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Page {page}/{total_pages}...")
        
        post_ids = get_post_ids_from_category_page(page)
        if not post_ids:
            print(f"  No listings, retrying...")
            time.sleep(3)
            post_ids = get_post_ids_from_category_page(page)
            if not post_ids:
                print(f"  Skipping page {page}")
                continue
        
        print(f"  Found {len(post_ids)} listings")
        
        page_data = scrape_page_parallel(post_ids, workers=max_workers)
        all_data.extend(page_data)
        
        pages_since_save += 1
        print(f"  Total: {len(all_data)}")
        
        save_checkpoint(page)
        
        if pages_since_save >= SAVE_EVERY_N_PAGES:
            df = pd.DataFrame(all_data)
            df = df.drop_duplicates(subset=["url"], keep='first')
            save_armenian_csv(df, OUTPUT_FILE_AM)
            pages_since_save = 0
        
        time.sleep(delay)
    
    df = pd.DataFrame(all_data)
    df = df.drop_duplicates(subset=["url"], keep='first')
    
    print(f"\n{'='*50}")
    print(f"COMPLETE! Total: {len(df)} records")
    
    save_armenian_csv(df, OUTPUT_FILE_AM)
    
    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)
    
    generate_english_csv(OUTPUT_FILE_AM, OUTPUT_FILE_EN)
    print(f"\nDONE!")
    return df


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Scrape list.am category 23 (Cars)")
    parser.add_argument("--start", type=int, default=1, help="Starting page number")
    parser.add_argument("--force", action="store_true", help="Start fresh (ignores existing data)")
    parser.add_argument("--threads", type=int, default=10, help="Number of threads")
    args = parser.parse_args()
    
    if args.force:
        if os.path.exists(OUTPUT_FILE_AM):
            os.remove(OUTPUT_FILE_AM)
        if os.path.exists(CHECKPOINT_FILE):
            os.remove(CHECKPOINT_FILE)
        print("Starting fresh...")
    
    scrape_with_progress(start_page=args.start, max_workers=args.threads)
