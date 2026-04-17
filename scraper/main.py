import os
import sys
import time
import random
import argparse
from datetime import datetime
from typing import List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper.config.settings import Settings
from scraper.scrapers import ListAmScraper
from scraper.services import CheckpointService, CSVService, TranslationService


class ScraperRunner:
    def __init__(self, settings: Settings, max_workers: int = 8):
        self._settings = settings
        self._scraper = ListAmScraper(settings, max_workers=max_workers)
        self._checkpoint_service = CheckpointService(settings)
        self._csv_service = CSVService(settings)
        self._translation_service = TranslationService(settings)

        self._cars_buffer: List = []
        self._failed_pages: List[int] = []
        self._total_listings_found: int = 0
        self._total_listings_scraped: int = 0
        self._pages_scraped: int = 0
        self._total_retries: int = 0

    def run(self, start_page: int = 1, force_start: bool = False, max_page_retries: int = 3):
        if force_start:
            self._checkpoint_service.clear()
            self._csv_service.clear()
            print("Starting fresh...")
        else:
            checkpoint = self._checkpoint_service.load()
            if checkpoint:
                start_page = checkpoint.last_page + 1
                self._failed_pages = checkpoint.failed_pages.copy()
                print(f"Resuming from page {start_page}")
                print(f"Failed pages to retry: {self._failed_pages}")

        total_pages = self._scraper.get_total_pages()
        print(f"Total pages: {total_pages}")
        print(f"Starting from page {start_page}")
        print("-" * 50)

        for page in range(start_page, total_pages + 1):
            self._process_page(page, total_pages, max_page_retries)

            if len(self._cars_buffer) >= self._settings.SAVE_EVERY_N_RECORDS:
                self._save_buffer()

        if self._cars_buffer:
            self._save_buffer()

        if self._failed_pages:
            self._retry_failed_pages(total_pages)

        self._finalize()

    def _process_page(self, page: int, total_pages: int, max_retries: int = 3):
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Page {page}/{total_pages}...", flush=True)

        listing_page = self._scraper.get_listing_page_ids(page)
        page_retries = 0

        while not listing_page.success and page_retries < max_retries:
            page_retries += 1
            print(f"  Page {page} failed, retry {page_retries}/{max_retries}...")
            time.sleep(2 * page_retries)
            listing_page = self._scraper.get_listing_page_ids(page)

        if not listing_page.success:
            print(f"  Failed to get listings after {max_retries} attempts: {listing_page.error}")
            self._failed_pages.append(page)
            self._checkpoint_service.add_failed_page(page)
            return

        self._total_listings_found += len(listing_page.post_ids)
        print(f"  Found {len(listing_page.post_ids)} listings", flush=True)

        cars = self._scraper.scrape_listings(listing_page.post_ids)
        self._cars_buffer.extend(cars)
        self._total_listings_scraped += len(cars)
        self._pages_scraped += 1

        print(f"  Scraped: {len(cars)}, Total: {self._total_listings_scraped}", flush=True)

        self._save_buffer()

        self._checkpoint_service.save(
            page=page,
            records_count=self._total_listings_scraped,
            pages_scraped=self._pages_scraped,
            listings_found=self._total_listings_found,
            listings_scraped=self._total_listings_scraped,
            failed_pages=self._failed_pages
        )

        time.sleep(random.uniform(1.0, 2.5))

    def _save_buffer(self):
        if not self._cars_buffer:
            return

        print(f"  Saving {len(self._cars_buffer)} records to CSV...", flush=True)
        self._csv_service.append_cars(self._cars_buffer)
        self._cars_buffer = []

    def _retry_failed_pages(self, total_pages: int):
        if not self._failed_pages:
            return

        print(f"\n{'='*50}")
        print(f"Retrying {len(self._failed_pages)} failed pages...")

        failed_to_retry = self._failed_pages.copy()
        self._failed_pages = []

        for page in failed_to_retry:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Retrying page {page}...")
            listing_page = self._scraper.get_listing_page_ids(page)

            if not listing_page.success:
                print(f"  Still failed: {listing_page.error}")
                self._failed_pages.append(page)
                continue

            cars = self._scraper.scrape_listings(listing_page.post_ids)
            if cars:
                self._csv_service.append_cars(cars)
                print(f"  Saved {len(cars)} records")

            retry_cars = self._scraper.retry_failed()
            if retry_cars:
                self._csv_service.append_cars(retry_cars)
                print(f"  Retry saved {len(retry_cars)} more records")

            time.sleep(0.5)

    def _finalize(self):
        print(f"\n{'='*50}")
        print(f"Scraping COMPLETE!")
        print(f"  Pages scraped: {self._pages_scraped}")
        print(f"  Listings found: {self._total_listings_found}")
        print(f"  Listings scraped: {self._total_listings_scraped}")
        print(f"  Failed pages: {len(self._failed_pages)}")

        self._checkpoint_service.clear()

        print(f"\nTranslating to English...")
        self._translation_service.translate_file()

        print(f"\n{'='*50}")
        print("ALL DONE!")
        print(f"  Armenian: {self._settings.output_path_am}")
        print(f"  English: {self._settings.output_path_en}")


def main():
    parser = argparse.ArgumentParser(description="Scrape list.am category 23 (Cars)")
    parser.add_argument("--start", type=int, default=1, help="Starting page number")
    parser.add_argument("--force", action="store_true", help="Start fresh (ignore checkpoint)")
    parser.add_argument("--workers", type=int, default=8, help="Number of threads")
    args = parser.parse_args()

    settings = Settings()
    settings.MAX_WORKERS = args.workers

    runner = ScraperRunner(settings, max_workers=args.workers)
    runner.run(start_page=args.start, force_start=args.force)


if __name__ == "__main__":
    main()