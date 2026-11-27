import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

# 1. Bezpośrednie kanały RSS czołowych redakcji
DIRECT_RSS = [
    {"url": "https://www.spiegel.de/schlagzeilen/index.rss", "code": "DE", "countryPl": "Niemcy", "countryEn": "Germany", "flag": "🇩🇪", "outlet": "Der Spiegel"},
    {"url": "https://www.faz.net/rss/aktuell/", "code": "DE", "countryPl": "Niemcy", "countryEn": "Germany", "flag": "🇩🇪", "outlet": "FAZ"},
    {"url": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "code": "US", "countryPl": "USA", "countryEn": "USA", "flag": "🇺🇸", "outlet": "The New York Times"},
    {"url": "https://feeds.bbci.co.uk/news/world/europe/rss.xml", "code": "GB", "countryPl": "Wielka Brytania", "countryEn": "United Kingdom", "flag": "🇬🇧", "outlet": "BBC News"},
    {"url": "https://www.theguardian.com/world/europe-news/rss", "code": "GB", "countryPl": "Wielka Brytania", "countryEn": "United Kingdom", "flag": "🇬🇧", "outlet": "The Guardian"},
    {"url": "https://www.lemonde.fr/europe/rss_full.xml", "code": "FR", "countryPl": "Francja", "countryEn": "France", "flag": "🇫🇷", "outlet": "Le Monde"},
    {"url": "https://www.pravda.com.ua/eng/rss/view_news/", "code": "UA", "countryPl": "Ukraina", "countryEn": "Ukraine", "flag": "🇺🇦", "outlet": "Ukrainska Pravda"},
]

# 2. Krajowe wyszukiwania (Google News RSS per kraj i język) - daje dziesiątki artykułów z Top 10 mediów każdego kraju
COUNTRY_FEEDS = [
    {"code": "DE", "countryPl": "Niemcy", "countryEn": "Germany", "flag": "🇩🇪", "q": "Polen OR Warschau", "hl": "de", "gl": "DE", "ceid": "DE:de"},
    {"code": "US", "countryPl": "USA", "countryEn": "USA", "flag": "🇺🇸", "q": "Poland OR Warsaw", "hl": "en-US", "gl": "US", "ceid": "US:en"},
    {"code": "GB", "countryPl": "Wielka Brytania", "countryEn": "United Kingdom", "flag": "🇬🇧", "q": "Poland OR Warsaw", "hl": "en-GB", "gl": "GB", "ceid": "GB:en"},
    {"code": "FR", "countryPl": "Francja", "countryEn": "France", "flag": "🇫🇷", "q": "Pologne OR Varsovie", "hl": "fr", "gl": "FR", "ceid": "FR:fr"},
    {"code": "UA", "countryPl": "Ukraina", "countryEn": "Ukraine", "flag": "🇺🇦", "q": "Польща OR Варшава", "hl": "uk", "gl": "UA", "ceid": "UA:uk"},
    {"code": "IT", "countryPl": "Włochy", "countryEn": "Italy", "flag": "🇮🇹", "q": "Polonia OR Varsavia", "hl": "it", "gl": "IT", "ceid": "IT:it"},
    {"code": "ES", "countryPl": "Hiszpania", "countryEn": "Spain", "flag": "🇪🇸", "q": "Polonia OR Varsovia", "hl": "es", "gl": "ES", "ceid": "ES:es"},
    {"code": "CZ", "countryPl": "Czechy", "countryEn": "Czechia", "flag": "🇨🇿", "q": "Polsko OR Varšava", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs"},
    {"code": "LT", "countryPl": "Litwa", "countryEn": "Lithuania", "flag": "🇱🇹", "q": "Lenkija OR Varšuva", "hl": "lt", "gl": "LT", "ceid": "LT:lt"},
    {"code": "SE", "countryPl": "Szwecja", "countryEn": "Sweden", "flag": "🇸🇪", "q": "Polen OR Warszawa", "hl": "sv", "gl": "SE", "ceid": "SE:sv"},
    {"code": "NO", "countryPl": "Norwegia", "countryEn": "Norway", "flag": "🇳🇴", "q": "Polen OR Warszawa", "hl": "no", "gl": "NO", "ceid": "NO:no"},
    {"code": "KR", "countryPl": "Korea Płd.", "countryEn": "South Korea", "flag": "🇰🇷", "q": "폴란드", "hl": "ko", "gl": "KR", "ceid": "KR:ko"},
    {"code": "JP", "countryPl": "Japonia", "countryEn": "Japan", "flag": "🇯🇵", "q": "ポーランド", "hl": "ja", "gl": "JP", "ceid": "JP:ja"},
    {"code": "CA", "countryPl": "Kanada", "countryEn": "Canada", "flag": "🇨🇦", "q": "Poland", "hl": "en-CA", "gl": "CA", "ceid": "CA:en"},
    {"code": "AU", "countryPl": "Australia", "countryEn": "Australia", "flag": "🇦🇺", "q": "Poland", "hl": "en-AU", "gl": "AU", "ceid": "AU:en"},
]

POLAND_TITLE_KEYWORDS = [
    "poland", "polish", "warsaw", "polska", "polen", "polnisch", "warschau",
    "pologne", "polonais", "varsovie", "polonia", "polaco", "polacca",
    "polsko", "polský", "lenkija", "польща", "польськ", "варшава",
    "польша", "폴란드", "ポーランド", "tusk", "nawrocki", "sikorski"
]


def is_about_poland(title: str) -> bool:
    t = title.lower()
    return any(kw in t for kw in POLAND_TITLE_KEYWORDS)


def classify_topic(text: str) -> str:
    t = text.lower()
    if any(w in t for w in ["nato", "army", "defense", "defence", "military", "ukraine", "border", "missile", "krieg", "armee", "armée", "otan", "weapons", "fighter", "tank", "troops", "security"]):
        return "Geopolitics & Defense"
    if any(w in t for w in ["economy", "gdp", "bank", "zloty", "trade", "investment", "energy", "wirtschaft", "économie", "finanz", "market", "business", "billion", "euro", "growth"]):
        return "Economy & Trade"
    if any(w in t for w in ["eu ", "brussels", "european", "commission", "union", "ue ", "europ"]):
        return "EU Relations"
    if any(w in t for w in ["film", "sport", "football", "tennis", "swiatek", "lewandowski", "culture", "festival", "music", "chopin", "tourism"]):
        return "Culture & Sports"
    return "Domestic Politics"


def heuristic_sentiment(text: str) -> float:
    t = text.lower()
    pos_words = ["growth", "boost", "strong", "record", "alliance", "ally", "success", "deal", "investment", "leader", "win", "support", "upgrade", "peace", "security", "wzrost", "sukces", "sojusz"]
    neg_words = ["crisis", "attack", "attentat", "divisée", "divided", "threat", "fear", "inquiet", "worry", "scandal", "crash", "protest", "conflict", "tension", "sanction", "error", "fehler", "war", "warning"]
    score = 0.05
    for w in pos_words:
        if w in t:
            score += 0.22
    for w in neg_words:
        if w in t:
            score -= 0.25
    return round(max(-0.95, min(0.95, score)), 2)


def translate_free_google(text: str, target_lang: str) -> str:
    """Darmowe tłumaczenie nagłówka bez klucza API jako fallback."""
    try:
        q = urllib.parse.quote(text)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={target_lang}&dt=t&q={q}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return "".join(part[0] for part in data[0] if part[0]).strip()
    except Exception:
        return text


def enrich_with_gemini_batch(articles: list[dict]) -> list[dict]:
    """Jeśli użytkownik dodał GEMINI_API_KEY w sekretach GitHuba, tłumaczy i ocenia sentyment jednym zapytaniem."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not articles:
        return articles

    items_to_process = articles[:35]
    payload_list = [{"id": a["id"], "title": a["originalTitle"], "country": a["countryEn"]} for a in items_to_process]

    prompt = (
        "You are a media intelligence analyst tracking global news about Poland. "
        "For each news headline below, return a JSON array of objects with keys: "
        "'id' (same integer), 'pl' (natural Polish translation of headline), "
        "'en' (natural English translation of headline), "
        "'sentiment' (float from -1.0 very negative toward Poland to +1.0 very positive toward Poland, 0.0 neutral), "
        "'topic' (one of: 'Geopolitics & Defense', 'Economy & Trade', 'EU Relations', 'Domestic Politics', 'Culture & Sports'). "
        f"Input: {json.dumps(payload_list, ensure_ascii=False)}"
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            raw_text = res["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw_text)
            by_id = {item["id"]: item for item in parsed}

            for art in articles:
                if art["id"] in by_id:
                    e = by_id[art["id"]]
                    art["translatedTitlePl"] = e.get("pl") or art["translatedTitlePl"]
                    art["translatedTitleEn"] = e.get("en") or art["translatedTitleEn"]
                    art["sentiment"] = round(float(e.get("sentiment", art["sentiment"])), 2)
                    if e.get("topic"):
                        art["topic"] = e["topic"]
            print("Wzbogacono artykuły przez Gemini API.")
    except Exception as exc:
        print(f"Gemini API pominięte ({exc}), używam tłumaczenia zapasowego.")

    return articles


def fetch_direct_rss() -> list[dict]:
    found = []
    for src in DIRECT_RSS:
        try:
            req = urllib.request.Request(src["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                root = ET.fromstring(resp.read())

            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or datetime.now(timezone.utc).isoformat()).strip()

                if link and title and is_about_poland(title):
                    art_id = int(hashlib.sha256(link.encode("utf-8")).hexdigest()[:12], 16)
                    found.append({
                        "id": art_id,
                        "countryCode": src["code"],
                        "countryPl": src["countryPl"],
                        "countryEn": src["countryEn"],
                        "flag": src["flag"],
                        "outlet": src["outlet"],
                        "url": link,
                        "originalTitle": title,
                        "translatedTitleEn": title,
                        "translatedTitlePl": title,
                        "topic": classify_topic(title),
                        "sentiment": heuristic_sentiment(title),
                        "publishedAt": pub,
                    })
        except Exception as e:
            print(f"RSS {src['outlet']} pominięty: {e}")
    return found


def fetch_country_feeds() -> list[dict]:
    found = []
    for cf in COUNTRY_FEEDS:
        q = urllib.parse.quote(cf["q"])
        url = f"https://news.google.com/rss/search?q={q}&hl={cf['hl']}&gl={cf['gl']}&ceid={cf['ceid']}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                root = ET.fromstring(resp.read())

            # Bierzemy po maksymalnie 3 najnowsze artykuły z każdego kraju, aby zachować równowagę geograficzną
            count_for_country = 0
            for item in root.findall(".//item"):
                if count_for_country >= 3:
                    break
                raw_title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or datetime.now(timezone.utc).isoformat()).strip()

                # Google News ma format: "Tytuł artykułu - Nazwa Redakcji"
                if " - " in raw_title:
                    title_part, outlet_part = raw_title.rsplit(" - ", 1)
                else:
                    title_part, outlet_part = raw_title, "National Press"

                if not link or not title_part or not is_about_poland(title_part):
                    continue

                art_id = int(hashlib.sha256(title_part.encode("utf-8")).hexdigest()[:12], 16)
                found.append({
                    "id": art_id,
                    "countryCode": cf["code"],
                    "countryPl": cf["countryPl"],
                    "countryEn": cf["countryEn"],
                    "flag": cf["flag"],
                    "outlet": outlet_part.strip(),
                    "url": link,
                    "originalTitle": title_part.strip(),
                    "translatedTitleEn": title_part.strip(),
                    "translatedTitlePl": title_part.strip(),
                    "topic": classify_topic(title_part),
                    "sentiment": heuristic_sentiment(title_part),
                    "publishedAt": pub,
                })
                count_for_country += 1
        except Exception as e:
            print(f"Kraj {cf['countryEn']} pominięty: {e}")
    return found


def main() -> None:
    previous = []
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                previous = json.load(f).get("articles", [])
        except Exception:
            pass

    previous_by_title = {a.get("originalTitle"): a for a in previous}

    fresh = fetch_direct_rss() + fetch_country_feeds()

    # Zachowujemy już przetłumaczone wpisy, a tłumaczymy tylko nowe
    new_to_translate = []
    merged = []
    seen_titles = set()

    for art in fresh + previous:
        key = art.get("originalTitle", "")
        if not key or key in seen_titles or not is_about_poland(key):
            continue
        seen_titles.add(key)

        if key in previous_by_title and previous_by_title[key].get("translatedTitlePl") != key:
            merged.append(previous_by_title[key])
        else:
            merged.append(art)
            new_to_translate.append(art)

    # Wzbogacenie przez Gemini API (jeśli jest klucz) lub darmowe tłumaczenie dla nowych artykułów
    if new_to_translate:
        if os.environ.get("GEMINI_API_KEY"):
            enrich_with_gemini_batch(new_to_translate)
        else:
            for art in new_to_translate[:25]:
                art["translatedTitlePl"] = translate_free_google(art["originalTitle"], "pl")
                art["translatedTitleEn"] = translate_free_google(art["originalTitle"], "en")
                art["topic"] = classify_topic(art["translatedTitleEn"])
                art["sentiment"] = heuristic_sentiment(art["translatedTitleEn"])
                time.sleep(0.2)

    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "totalTracked": len(merged),
        "articles": merged[:60],
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Gotowe! Zapisano {len(output['articles'])} artykułów z {len({a['countryCode'] for a in output['articles']})} krajów.")


if __name__ == "__main__":
    main()
