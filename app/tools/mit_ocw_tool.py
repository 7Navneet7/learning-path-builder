"""
Phase A - Tool 3: MIT OpenCourseWare ingestion via Google Programmable Search
(restricted to ocw.mit.edu). TOS-compliant: uses Google's official Custom
Search JSON API rather than scraping OCW's site or relying on MIT's now-
discontinued global RSS feeds.
"""
from typing import List, Dict
import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings

GOOGLE_CSE_URL = "https://www.googleapis.com/customsearch/v1"


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=6))
def _cse_search(query: str, num: int) -> dict:
    if not settings.YOUTUBE_API_KEY or not settings.GOOGLE_CSE_CX:
        raise RuntimeError("YOUTUBE_API_KEY or GOOGLE_CSE_CX missing from environment.")

    params = {
        "key": settings.YOUTUBE_API_KEY,   # same Google Cloud key, Custom Search API enabled on it
        "cx": settings.GOOGLE_CSE_CX,
        "q": query,
        "num": min(num, 10),               # Custom Search API caps at 10 results per request
    }
    resp = requests.get(GOOGLE_CSE_URL, params=params, timeout=settings.REQUEST_TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def fetch_mit_ocw_materials(topic: str, max_results: int = 5) -> List[Dict]:
    """
    Searches MIT OpenCourseWare (ocw.mit.edu) via Google's Custom Search JSON
    API, scoped to ocw.mit.edu by the Programmable Search Engine's site
    restriction (configured at programmablesearchengine.google.com).

    Returns a list of:
        {
            "course_title": str,
            "description": str,
            "url": str,
        }
    """
    data = _cse_search(topic, max_results)
    items = data.get("items", [])

    results = []
    for item in items[:max_results]:
        results.append({
            "course_title": item.get("title", ""),
            "description": item.get("snippet", ""),
            "url": item.get("link", ""),
        })
    return results