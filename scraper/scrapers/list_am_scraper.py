import re
import random
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Optional, Set
from collections import deque
import time
from ..models.car import Car, ListingPage
from ..scrapers.base_scraper import BaseScraper
from ..scrapers.listing_parser import ListingParser
from ..config.settings import Settings


class RetryQueue:
    def __init__(self, max_retries: int = 3):
        self._queue: deque = deque()
        self._max_retries = max_retries
        self._retry_count: dict = {}

    def add(self, post_id: int):
        if post_id not in self._retry_count:
            self._retry_count[post_id] = 0
        if self._retry_count[post_id] < self._max_retries:
            self._queue.append(post_id)
            self._retry_count[post_id] += 1

    def get_all(self) -> List[int]:
        items = list(self._queue)
        self._queue.clear()
        return items

    def is_empty(self) -> bool:
        return len(self._queue) == 0

    def size(self) -> int:
        return len(self._queue)


class ListAmScraper(BaseScraper):
    def __init__(self, settings: Settings, max_workers: int = 5):
        super().__init__(settings)
        self._max_workers = max_workers
        self._session = requests.Session()
        self._session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        self._parser = ListingParser(settings)
        self._retry_queue = RetryQueue(max_retries=5)
        self._failed_pages: Set[int] = set()

        self._last_request_time = 0
        self._total_requests = 0
        self._failed_requests = 0
        self._consecutive_errors = 0
        self._is_slowed = False

    def _calculate_delay(self) -> float:
        min_delay = self._settings.REQUEST_DELAY_MIN
        max_delay = self._settings.REQUEST_DELAY_MAX
        base_delay = random.uniform(min_delay, max_delay)

        if self._settings.ADAPTIVE_ENABLED and self._is_slowed:
            base_delay *= self._settings.ADAPTIVE_SLOWDOWN_FACTOR

        return base_delay

    def _throttle_request(self):
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self._calculate_delay():
            time.sleep(self._calculate_delay() - elapsed)
        self._last_request_time = time.time()
        self._total_requests += 1

    def _record_success(self):
        self._consecutive_errors = 0
        if self._is_slowed and self._get_error_rate() < self._settings.ERROR_RATE_THRESHOLD * 0.5:
            self._is_slowed = False

    def _record_error(self):
        self._failed_requests += 1
        self._consecutive_errors += 1
        if self._settings.ADAPTIVE_ENABLED:
            if self._consecutive_errors >= 3 or self._get_error_rate() > self._settings.ERROR_RATE_THRESHOLD:
                self._is_slowed = True

    def _get_error_rate(self) -> float:
        if self._total_requests == 0:
            return 0.0
        return self._failed_requests / self._total_requests

    def get_listing_page_ids(self, page: int) -> ListingPage:
        url = self.get_page_url(page)
        listing_page = ListingPage(page_number=page)
        backoff = 1.0

        for attempt in range(3):
            try:
                resp = self._session.get(url, timeout=self._settings.REQUEST_TIMEOUT)

                if resp.status_code == 200:
                    self._record_success()
                    break
                elif resp.status_code in [403, 503, 429]:
                    self._record_error()
                    wait_time = min(backoff, 10)
                    print(f"    Page {page}: Got {resp.status_code}, waiting {wait_time:.1f}s...")
                    time.sleep(wait_time)
                    backoff *= 1.5
                    continue
                else:
                    listing_page.error = f"HTTP {resp.status_code}"
                    return listing_page

            except Exception as e:
                listing_page.error = str(e)
                if attempt < 2:
                    time.sleep(min(backoff, 10))
                    backoff *= 1.5
                    continue
                return listing_page

        if resp.status_code != 200:
            listing_page.error = f"HTTP {resp.status_code}"
            return listing_page

        try:
            soup = BeautifulSoup(resp.text, "lxml")
            for script in soup.find_all("script"):
                if script.string and "post_data" in script.string:
                    match = re.search(r'"post_data"\s*:\s*\[(.*?)\]', script.string, re.DOTALL)
                    if match:
                        items = re.findall(r'"post_id"\s*:\s*(\d+)', match.group(1))
                        listing_page.post_ids = [int(x) for x in items]
                        break

            if not listing_page.post_ids:
                for item in soup.find_all("div", class_="t"):
                    a = item.find("a")
                    if a and a.get("href"):
                        match = re.search(r'/item/(\d+)', a["href"])
                        if match:
                            listing_page.post_ids.append(int(match.group(1)))

            listing_page.success = len(listing_page.post_ids) > 0
            listing_page.post_ids = list(set(listing_page.post_ids))
        except Exception as e:
            listing_page.error = str(e)

        return listing_page

    def scrape_listing(self, post_id: int) -> Optional[Car]:
        url = self.get_listing_url(post_id)
        backoff = 1.0

        for attempt in range(3):
            try:
                resp = self._session.get(url, timeout=15)
                if resp.status_code == 200:
                    return self._parser.parse(resp.text, post_id, url)
                elif resp.status_code in [403, 503, 429]:
                    time.sleep(min(backoff, 5))
                    backoff *= 1.5
                    continue
                return None
            except Exception:
                if attempt < 2:
                    time.sleep(min(backoff, 5))
                    backoff *= 1.5
        return None

    def scrape_listings(self, post_ids: List[int]) -> List[Car]:
        results = []
        failed = []

        with ThreadPoolExecutor(max_workers=self._max_workers) as executor:
            futures = {executor.submit(self.scrape_listing, pid): pid for pid in post_ids}
            for future in as_completed(futures):
                post_id = futures[future]
                try:
                    car = future.result()
                    if car:
                        results.append(car)
                    else:
                        failed.append(post_id)
                except Exception:
                    failed.append(post_id)

        for post_id in failed:
            self._retry_queue.add(post_id)

        return results

    def retry_failed(self) -> List[Car]:
        if self._retry_queue.is_empty():
            return []

        print(f"  Retrying {self._retry_queue.size()} failed listings...")
        failed_ids = self._retry_queue.get_all()
        return self.scrape_listings(failed_ids)

    def get_total_pages(self) -> int:
        try:
            resp = self._session.get(
                self._settings.category_url,
                timeout=self._settings.REQUEST_TIMEOUT
            )
            if resp.status_code == 200:
                match = re.search(r'"total_rows"\s*:\s*(\d+)', resp.text)
                if match:
                    total = int(match.group(1))
                    return (total // 50) + 2
        except Exception:
            pass
        return self._settings.TOTAL_PAGES