"""
Crawler agent для Жори.
Запускается по расписанию (Render cron), ищет статьи и заливает в LightRAG.
"""

import os
import time
import json
import urllib.request as _urllib

import httpx
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS

LIGHTRAG_URL = os.environ["LIGHTRAG_URL"].rstrip("/")

# Темы для поиска — расширяй как хочешь
TOPICS = [
    "химия для клининга безопасность совместимость",
    "профессиональный клининг технологии уборки генеральная",
    "Clinex средства профессиональная химия применение",
    "удаление ржавчины накипи известкового налёта",
    "химчистка мягкой мебели ковров технология",
    "первая помощь химический ожог кожа глаза",
    "хранение профессиональной химии техника безопасности",
    "уборка после ремонта строительная пыль технология",
    "дезинфекция санузел плесень цвель средства",
    "клининг бизнес стандарты качество",
    "что нельзя смешивать бытовая химия опасно",
    "как правильно разводить концентрат химия клининг",
]


def search_topic(topic: str, max_results: int = 4) -> list[dict]:
    with DDGS() as ddgs:
        return list(ddgs.text(topic, max_results=max_results))


def fetch_page_text(url: str) -> str:
    try:
        resp = httpx.get(
            url,
            timeout=10,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; ZhoraBot/1.0)"},
        )
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        # Убираем пустые строки, берём первые 6000 символов
        lines = [l for l in text.splitlines() if l.strip()]
        return "\n".join(lines)[:6000]
    except Exception as exc:
        print(f"    fetch failed ({url[:60]}): {exc}")
        return ""


def insert_document(text: str) -> bool:
    try:
        data = json.dumps({"text": text}).encode()
        req = _urllib.Request(
            f"{LIGHTRAG_URL}/insert",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with _urllib.urlopen(req, timeout=60) as resp:
            return resp.status == 200
    except Exception as exc:
        print(f"    insert failed: {exc}")
        return False


def main() -> None:
    print(f"=== Crawler start. Topics: {len(TOPICS)} ===")
    total = 0

    for topic in TOPICS:
        print(f"\n[topic] {topic}")
        try:
            results = search_topic(topic)
        except Exception as exc:
            print(f"  search failed: {exc}")
            continue

        for r in results:
            url = r.get("href", "")
            title = r.get("title", "")
            snippet = r.get("body", "")

            if not url:
                continue

            print(f"  → {title[:70]}")

            page_text = fetch_page_text(url)
            content = page_text if len(page_text) > 300 else snippet

            if len(content) < 100:
                continue

            doc = f"Тема: {topic}\nЗаголовок: {title}\nИсточник: {url}\n\n{content}"

            if insert_document(doc):
                total += 1
                print(f"    ✓ inserted ({total})")

            time.sleep(1.5)

        time.sleep(3)

    print(f"\n=== Done. Inserted {total} documents. ===")


if __name__ == "__main__":
    main()
