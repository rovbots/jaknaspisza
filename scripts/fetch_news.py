import hashlib
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone

TOP_OUTLETS = {
    "spiegel.de": {"country_pl": "Niemcy", "country_en": "Germany", "code": "DE", "flag": "🇩🇪", "outlet": "Der Spiegel"},
    "faz.net": {"country_pl": "Niemcy", "country_en": "Germany", "code": "DE", "flag": "🇩🇪", "outlet": "FAZ"},
    "nytimes.com": {"country_pl": "USA", "country_en": "USA", "code": "US", "flag": "🇺🇸", "outlet": "The New York Times"},
    "washingtonpost.com": {"country_pl": "USA", "country_en": "USA", "code": "US", "flag": "🇺🇸", "outlet": "Washington Post"},
    "bbc.co.uk": {"country_pl": "Wielka Brytania", "country_en": "United Kingdom", "code": "GB", "flag": "🇬🇧", "outlet": "BBC News"},
    "theguardian.com": {"country_pl": "Wielka Brytania", "country_en": "United Kingdom", "code": "GB", "flag": "🇬🇧", "outlet": "The Guardian"},
    "lemonde.fr": {"country_pl": "Francja", "country_en": "France", "code": "FR", "flag": "🇫🇷", "outlet": "Le Monde"},
    "pravda.com.ua": {"country_pl": "Ukraina", "country_en": "Ukraine", "code": "UA", "flag": "🇺🇦", "outlet": "Ukrainska Pravda"},
    "chosun.com": {"country_pl": "Korea Płd.", "country_en": "South Korea", "code": "KR", "flag": "🇰🇷", "outlet": "Chosun Ilbo"},
}


def load_existing_data(path: str = "data.json") -> dict:
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"updatedAt": None, "totalTracked": 0, "articles": []}


def fetch_gdelt_articles() -> list[dict]:
    query = urllib.parse.quote("(Poland OR Polska OR Polen OR Pologne OR Polonia)")
    url = (
        f"https://api.gdeltproject.org/api/v2/doc/doc"
        f"?query={query}&mode=artlist&maxrecords=100&format=json&sort=datedesc"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "JakNasPisza-Bot/1.0"})

    with urllib.request.urlopen(req, timeout=25) as response:
        body = response.read().decode("utf-8", errors="replace").strip()
        if not body.startswith("{"):
            raise ValueError(f"GDELT nie zwrócił JSON-a: {body[:120]}")
        raw_data = json.loads(body)

    articles = []
    seen_urls = set()

    for item in raw_data.get("articles", []):
        article_url = (item.get("url") or "").strip()
        if not article_url or article_url in seen_urls:
            continue

        domain = (item.get("domain") or "").lower()
        matched_meta = next((meta for key, meta in TOP_OUTLETS.items() if key in domain), None)
        if not matched_meta:
            continue

        seen_urls.add(article_url)
        title = (item.get("title") or "").strip()
        t_low = title.lower()

        if any(w in t_low for w in ["nato", "army", "defense", "defence", "military", "ukraine", "border", "missile"]):
            topic = "Geopolitics & Defense"
        elif any(w in t_low for w in ["economy", "gdp", "bank", "zloty", "trade", "investment", "energy"]):
            topic = "Economy & Trade"
        elif any(w in t_low for w in ["eu", "brussels", "european", "commission"]):
            topic = "EU Relations"
        else:
            topic = "Domestic Politics"

        article_id = int(hashlib.sha256(article_url.encode("utf-8")).hexdigest()[:12], 16)

        articles.append({
            "id": article_id,
            "countryCode": matched_meta["code"],
            "countryPl": matched_meta["country_pl"],
            "countryEn": matched_meta["country_en"],
            "flag": matched_meta["flag"],
            "outlet": matched_meta["outlet"],
            "url": article_url,
            "originalTitle": title,
            "translatedTitleEn": title,
            "translatedTitlePl": title,
            "topic": topic,
            "sentiment": 0.15,
            "publishedAt": item.get("seendate") or datetime.now(timezone.utc).isoformat(),
        })

    return articles[:40]


def main() -> None:
    previous = load_existing_data("data.json")
    try:
        articles = fetch_gdelt_articles()
    except Exception as exc:
        print(f"Błąd pobierania z GDELT: {exc}")
        articles = previous.get("articles", [])

    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "totalTracked": len(articles),
        "articles": articles,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
