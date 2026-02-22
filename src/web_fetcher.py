"""
web_fetcher.py
Fetches a webpage and extracts usable text content plus any
embedded structured data (JSON-LD, geo meta tags).
"""

import json
import requests
from bs4 import BeautifulSoup

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def fetch_page(url: str, timeout: int = 30) -> dict:
    """
    Fetch a webpage and return a structured dict with:
      - url          : original URL
      - title        : page <title>
      - text         : visible text (up to 50 000 chars)
      - json_ld      : list of JSON-LD objects found in <script> tags
      - meta_geo     : {lat, lon} if geo.position meta tag exists
      - status_code  : HTTP status code
    """
    headers = {"User-Agent": _USER_AGENT}
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # --- Page title ---
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # --- Visible text (remove scripts / styles) ---
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    raw_text = soup.get_text(separator="\n", strip=True)
    # Collapse excessive blank lines
    lines = [ln for ln in raw_text.splitlines() if ln.strip()]
    text = "\n".join(lines)[:50_000]

    # --- JSON-LD structured data ---
    json_ld = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            if isinstance(data, list):
                json_ld.extend(data)
            else:
                json_ld.append(data)
        except (json.JSONDecodeError, TypeError):
            pass

    # --- Geo meta tag ---
    meta_geo = {}
    geo_tag = soup.find("meta", attrs={"name": "geo.position"})
    if geo_tag:
        content = geo_tag.get("content", "")
        parts = content.split(";")
        if len(parts) == 2:
            try:
                meta_geo = {
                    "lat": float(parts[0].strip()),
                    "lon": float(parts[1].strip()),
                }
            except ValueError:
                pass

    return {
        "url": url,
        "title": title,
        "text": text,
        "json_ld": json_ld,
        "meta_geo": meta_geo,
        "status_code": response.status_code,
    }
