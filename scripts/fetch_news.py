import json
import os
import urllib.request
import urllib.parse
from datetime import datetime, timezone

# Mapowanie domen Top 10 dla wybranych krajów (możesz dowolnie rozbudować)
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

def fetch_gdelt_articles():
    # Zapytanie do darmowego GDELT DOC 2.0 API (szuka: Poland / Polska / Polen / Pologne)
    query = urllib.parse.quote('(Poland OR Polska OR Polen OR Pologne OR Polonia)')
    url = f"https://api.gdeltproject.org/api/v2/doc/doc?query={query}&mode=artlist&maxrecords=75&format=json&sort=datedesc"
    
    req = urllib.request.Request(url, headers={'User-Agent': 'JakNasPisza-Bot/1.0'})
    with urllib.request.urlopen(req, timeout=20) as response:
        raw_data = json.loads(response.read().decode('utf-8'))

    articles = []
    for item in raw_data.get("articles", []):
        domain = item.get("domain", "").lower()
        # Dopasowanie do listy Top 10 wydawców
        matched_meta = None
        for key, meta in TOP_OUTLETS.items():
            if key in domain:
                matched_meta = meta
                break
        
        if not matched_meta:
            continue

        # Prosta klasyfikacja tematu po słowach kluczowych w tytule
        title = item.get("title", "")
        t_low = title.lower()
        if any(w in t_low for w in ["nato", "army", "defense", "military", "ukraine", "border", "missile"]):
            topic = "Geopolitics & Defense"
        elif any(w in t_low for w in ["economy", "gdp", "bank", "zloty", "trade", "investment", "energy"]):
            topic = "Economy & Trade"
        elif any(w in t_low for w in ["eu", "brussels", "european", "commission"]):
            topic = "EU Relations"
        else:
            topic = "Domestic Politics"

        articles.append({
            "id": abs(hash(item.get("url"))),
            "countryCode": matched_meta["code"],
            "countryPl": matched_meta["country_pl"],
            "countryEn": matched_meta["country_en"],
            "flag": matched_meta["flag"],
            "outlet": matched_meta["outlet"],
            "url": item.get("url"),
            "originalTitle": title,
            "translatedTitleEn": title,
            "translatedTitlePl": title, # Tutaj można podpiąć darmowe Gemini API do tłumaczenia na PL
            "topic": topic,
            "sentiment": 0.15, # Punkt wyjścia (GDELT / LLM)
            "publishedAt": item.get("seendate", datetime.now(timezone.utc).isoformat())
        })

    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "totalTracked": len(articles),
        "articles": articles[:40]
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    fetch_gdelt_articles()
