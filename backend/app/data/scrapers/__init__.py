"""
Scrapers de données boursières marocaines.
"""

from .boursa_scraper import BoursaScraper
from .yahoo_scraper import YahooScraper

__all__ = ["BoursaScraper", "YahooScraper"]
