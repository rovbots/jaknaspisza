import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

# 1. Bezpośrednie kanały RSS z Top 10 światowych mediów (zero limitów IP na GitHub Actions)
RSS_SOURCES = [
    {"url": "https://www.spiegel.de/schlagzeilen/index.rss", "code": "DE", "countryPl": "Niemcy", "countryEn": "Germany", "flag": "🇩🇪", "outlet": "Der Spiegel"},
    {"url": "https://www.faz.net/rss/aktuell/", "code": "DE", "countryPl": "Niemcy", "countryEn": "Germany", "flag": "🇩🇪", "outlet": "FAZ"},
    {"url": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "code": "US", "countryPl": "USA", "countryEn": "USA", "flag": "🇺🇸", "outlet": "The New York Times"},
    {"url": "https://feeds.bbci.co.uk/news/world/europe/rss.xml", "code": "GB", "countryPl": "Wielka Brytania", "countryEn": "United Kingdom", "flag": "🇬🇧", "outlet": "BBC News"},
    {"url": "https://www.theguardian.com/world/europe-news/rss", "code": "GB", "countryPl": "Wielka Brytania", "countryEn": "United Kingdom", "flag": "🇬🇧", "outlet": "The Guardian"},
    {"url": "https://www.lemonde.fr/europe/rss_full.xml", "code": "FR", "countryPl": "Francja", "countryEn": "France", "flag": "🇫🇷", "outlet": "Le Monde"},
    {"url": "https://www.pravda.com.ua/eng/rss/view_news/", "code": "UA", "countryPl": "Ukraina", "countryEn": "Ukraine", "flag": "🇺🇦", "outlet": "Ukrainska Pravda"},
]

TOP_OUTLETS_GDELT = {
    "spiegel.de": {"countryPl": "Niemcy", "countryEn": "Germany", "code": "DE", "flag": "🇩🇪", "outlet": "Der Spiegel"},
    "faz.net": {"countryPl": "Niemcy", "countryEn": "Germany", "code": "DE", "flag": "🇩🇪", "outlet": "FAZ"},
    "nytimes.com": {"countryPl": "USA", "countryEn": "USA", "code": "US", "flag": "🇺🇸", "outlet": "The New York Times"},
    "bbc.co.uk": {"countryPl": "Wielka Brytania", "countryEn": "United Kingdom", "code": "GB", "flag": "🇬🇧", "outlet": "BBC News"},
    "theguardian.com": {"countryPl": "Wielka Brytania", "countryEn": "United Kingdom", "code": "GB", "flag": "🇬🇧", "outlet": "The Guardian"},
    "lemonde.fr": {"countryPl": "Francja", "countryEn": "France", "code": "FR", "flag": "🇫🇷", "outlet": "Le Monde"},
    "pravda.com.ua": {"countryPl": "Ukraina", "countryEn": "Ukraine", "code": "UA", "flag": "🇺🇦", "outlet": "Ukrainska Pravda"},
    "chosun.com": {"countryPl": "Korea Płd.", "countryEn": "South Korea", "code": "KR", "flag": "🇰🇷", "outlet": "Chosun Ilbo"},
}

POLAND_KEYWORDS = [
    "poland", "polish", "warsaw", "polska", "polen", "polnisch", "warschau",
    "pologne", "polonais", "varsovie", "polonia", "польша", "польщі", "варшава"
]


def classify_topic(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ["nato", "army", "defense", "defence", "military", "ukraine", "border", "missile", "krieg", "armee", "armée", "otan"]):
        return "Geopolitics & Defense"
    if any(w in t for w in ["economy", "gdp", "bank", "zloty", "trade", "investment", "energy", "wirtschaft", "économie"]):
        return "Economy & Trade"
    if any(w in t for w in ["eu", "brussels", "european", "commission", "union", "ue"]):
        return "EU Relations"
    return "Domestic Politics"


def make_article(meta: dict, url: str, title: str, published_at: str) -> dict:
    article_id = int(hashlib.sha256(url.encode("utf-8")).hexdigest()[:12], 16)
    return {
        "id": article_id,
        "countryCode": meta["code"],
        "countryPl": meta["countryPl"],
        "countryEn": meta["countryEn"],
        "flag": meta["flag"],
        "outlet": meta["outlet"],
        "url": url,
        "originalTitle": title,
        "translatedTitleEn": title,
        "translatedTitlePl": title,
        "topic": classify_topic(title),
        "sentiment": 0.15,
        "publishedAt": published_at,
    }


def fetch_rss_articles() -> list[dict]:
    found = []
    for src in RSS_SOURCES:
        try:
            req = urllib.request.Request(
                src["url"],
                headers={"User-Agent": "Mozilla/5.0 (compatible; JakNasPisza/1.0)"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)

            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or datetime.now(timezone.utc).isoformat()).strip()

                haystack = f"{title} {desc}".lower()
                if link and title and any(kw in haystack for kw in POLAND_KEYWORDS):
                    found.append(make_article(src, link, title, pub_date))
        except Exception as e:
            print(f"Pominięto RSS {src['outlet']}: {e}")
    return found


def fetch_gdelt_optional() -> list[dict]:
    query = urllib.parse.quote("(Poland OR Polska OR Polen OR Pologne)")
    url = f"https://api.gdeltproject.org/api/v2/doc/doc?query={query}&mode=artlist&maxrecords=75&format=json&sort=datedesc"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; JakNasPisza/1.0)"})

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="replace").strip()
            if not body.startswith("{"):
                return []
            raw_data = json.loads(body)
    except urllib.error.HTTPError as e:
        print(f"GDELT limit ({e.code}) - kontynuuję na samych kanałach RSS.")
        return []
    except Exception as e:
        print(f"GDELT niedostępny ({e}) - kontynuuję na samych kanałach RSS.")
        return []

    found = []
    for item in raw_data.get("articles", []):
        article_url = (item.get("url") or "").strip()
        domain = (item.get("domain") or "").lower()
        meta = next((m for k, m in TOP_OUTLETS_GDELT.items() if k in domain), None)
        if article_url and meta:
            title = (item.get("title") or "").strip()
            pub = item.get("seendate") or datetime.now(timezone.utc).isoformat()
            found.append(make_article(meta, article_url, title, pub))
    return found


def main() -> None:
    previous_articles = []
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                previous_articles = json.load(f).get("articles", [])
        except Exception:
            pass

    rss_items = fetch_rss_articles()
    time.sleep(1)
    gdelt_items = fetch_gdelt_optional()

    # Łączymy nowe z poprzednimi (bez duplikatów po URL), aby historia narastała
    merged = []
    seen_urls = set()
    for art in rss_items + gdelt_items + previous_articles:
        if art["url"] not in seen_urls:
            seen_urls.add(art["url"])
            merged.append(art)

    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "totalTracked": len(merged),
        "articles": merged[:60],
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Zapisano {len(output['articles'])} artykułów (nowe RSS: {len(rss_items)}, GDELT: {len(gdelt_items)}).")


if __name__ == "__main__":
    main()
