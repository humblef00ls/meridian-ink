"""Collect only public news syndication feeds. Rank, de-duplicate and date stories."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlsplit
import re
import subprocess
import xml.etree.ElementTree as ET

FEEDS = [
    ("BBC", "World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC", "Tech", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("BBC", "Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("Al Jazeera", "World", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("NYT", "World", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    ("NYT", "Business", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml"),
    ("NYT", "Tech", "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml"),
    ("CNBC", "Business", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("CNBC", "Business", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),
    ("CNBC", "Business", "https://www.cnbc.com/id/10000664/device/rss/rss.html"),
    ("CNBC", "Business", "https://www.cnbc.com/id/100727362/device/rss/rss.html"),
    ("OpenAI", "Lab", "https://openai.com/news/rss.xml"),
    ("Techmeme", "Tech", "https://techmeme.com/feed.xml"),
    ("gCaptain", "World", "https://gcaptain.com/feed/"),
    (
        "MIT Tech Review",
        "AI",
        "https://www.technologyreview.com/topic/artificial-intelligence/feed",
    ),
    (
        "The Verge",
        "AI",
        "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    ),
    ("Ars Technica", "AI", "https://arstechnica.com/ai/feed/"),
    ("Supply Chain Dive", "Trade", "https://www.supplychaindive.com/feeds/news/"),
    (
        "Economic Times",
        "India",
        "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    ),
    (
        "Economic Times",
        "India",
        "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms",
    ),
    ("The Hindu", "India", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("BBC", "India", "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml"),
]
TOPICS = {
    "AI": r"AI|A\.I|LLMs?|OpenAI|Anthropic|Gemini|DeepMind|ChatGPT|Nvidia|Claude|artificial intelligence|data cent(?:er|re)s?|machine learning|GPT-\d|deepseek|AI agents?|AI chips?|inference|GPU[s]?",
    "Markets": r"Nasdaq|VIX|S&P|Dow Jones|equities|Wall Street|stocks?|indices|Fed|Treasur(?:y|ies)|yields?|bitcoin|bond[s]?|inflation|GDP|Brent|oil prices?|crude|rates?|dollar|gold|central bank|futures|Federal Reserve|payrolls?|earnings|IPO|selloff|interest rates?|markets?",
    "Conflict": r"Ukraine|Russia[n]?|war|Gaza|Kyiv|Israel[i]?|bombing|airstrikes?|truce|ceasefire|Yemen[i]?|Houthi[s]?|strikes?|sanctions|missiles?|Sudan|Hormuz|Iran(?:ian)?|defen[cs]e|military|Taiwan|invasion|nuclear|fighting|drones?|attacks?|rebels?|NATO|Hezbollah",
    "Trade": r"trade|tariffs?|exports?|imports?|sanctions|freight|ports?|shipping|shipments?|tankers?|supply chain[s]?|embargo|customs|container[s]?|blockade|chip curbs|logistics|reshoring|manufacturing|duties|rare earths?|WTO",
    "India": r"India[n]?|Delhi|Bengaluru|Mumbai|Modi|RBI|Nifty|Sensex|rupee",
    "Cuba": r"Cuba[n]?|Havana",
}
PATTERNS = {k: re.compile(r"\b(?:" + v + r")\b", re.I) for k, v in TOPICS.items()}
NOISE = re.compile(
    r"\b(?:top \d+|daily quiz|helmets?|two-wheelers|in six charts|return Christmas|cryptanalysis|stocks? to buy|here.s how|how to|should you|your portfolio|smart money|opinion|live updates|podcast|horoscope|stock picks|your 401|what to watch|my bank|recap|as it happened|wedding season|best deals|year in review|multibagger|double-whammy|how the world|takeaways|stock recommendations|investment case|may cover|how to trade|year that|what happens next|travel insurance|world reacts|what does|think twice|penny stocks?|you need to know|explained:|what to know)\b",
    re.I,
)
MATERIAL = re.compile(
    r"\b(?:cuts?|invests?|charges?|launches?|unveils?|approves?|issues?|imposes?|raises?|curbs?|signs?|acquires?|strikes?|kills?|bans?|falls?|climb[s]?|breakthrough|releases?|surges?|seizes?|suspends?|blocks?|declares?|orders?|halts?|agrees?|warns?|hits?|cancels?|plunges?|rises?|closes?|extends?)\b",
    re.I,
)
FOCUS = re.compile(
    r"\b(?:US|U\.S|America[n]?|Washington|China|Fed|Trump|OpenAI|Meta|Anthropic|Nvidia|DeepMind|GPT|Google|futures|AI chips?|Cuba|Hormuz|Ukraine|RBI|rupee|Nifty|India|Iran|Taiwan)\b",
    re.I,
)


def fetch(url):
    return subprocess.check_output(
        [
            "curl",
            "-fsSL",
            "--max-time",
            "16",
            "--max-filesize",
            "12000000",
            "--proto",
            "=https",
            "-A",
            "Mozilla/5.0",
            url,
        ],
        stderr=subprocess.PIPE,
    )


def clean(value):
    value = re.sub(r"<[^>]*>", " ", unescape(value or ""))
    return " ".join(unescape(value).split()).replace("\u200b", "").replace("\u00ad", "")


def parse_feed(feed, now):
    source, desk, url = feed
    root = ET.fromstring(fetch(url))
    stories = []
    for item in (root.findall(".//item") or root.findall(".//{*}entry"))[:85]:
        title = clean(item.findtext("{*}title"))
        node = item.find("{*}link")
        if node is None:
            continue
        link = (node.get("href") or node.text or "").strip()
        if not (
            18 <= len(title) <= 185
            and urlsplit(link).scheme == "https"
            and len(link) < 600
        ):
            continue
        when = (
            item.findtext("pubDate")
            or item.findtext("{*}published")
            or item.findtext("{*}updated")
        )
        try:
            stamp = (
                datetime.fromisoformat(when)
                if when[:4].isdigit()
                else parsedate_to_datetime(when)
            ).astimezone(timezone.utc)
        except (ValueError, AttributeError, TypeError, OverflowError):
            continue
        age = (now - stamp).total_seconds() / 3600
        if not 0 <= age <= 96 or NOISE.search(title):
            continue
        topics = [name for name, rx in PATTERNS.items() if rx.search(title)]
        if desk in ("AI", "Trade", "India", "Cuba") and desk not in topics:
            topics.append(desk)
        if desk == "Lab":
            topics = ["AI"]
        if "Conflict" in topics and "trade truce" in title.lower():
            topics.remove("Conflict")
        if source == "Techmeme" and "AI" not in topics:
            continue
        if "Trade" in topics and re.search(
            "early trade|Adani Ports|trade higher|shares trade|markets trade",
            title,
            re.I,
        ):
            topics.remove("Trade")
        if not topics:
            continue
        if "Markets" in topics and not re.search(
            "stock|bond|futures|investment|financial|trade|Fed|inflation|yield|gold|oil|markets|dollar|GDP|treasury|equities|Nasdaq|index|S&P|rate cut|bitcoin|economic",
            title,
            re.I,
        ):
            topics.remove("Markets")
        if (
            "India" in topics
            and desk == "India"
            and not re.search(
                "RBI|econom|rupee|Nifty|Sensex|G[D]P|India|trade|industrial|bond|tech|exports?|imports?|defen[cs]e|bank|inflation|drought|invest",
                title,
                re.I,
            )
        ):
            continue
        if not topics:
            continue
        deck = clean(item.findtext("description") or item.findtext("{*}summary") or "")
        deck = re.split(
            "Continue reading|Read the full story|The post |Read more|\u2026", deck
        )[0].strip()
        if deck.lower().startswith(title.lower()):
            deck = deck[len(title) :].strip()
        score = (
            -age * 0.72
            + 8 * bool(MATERIAL.search(title))
            + 8 * bool(FOCUS.search(title))
            + 4 * (len(topics) > 1)
            + 3 * (len(deck) > 52)
        )
        if desk == "Lab":
            score += 12
        if source == "Techmeme":
            title = re.sub(r" \([^()]+\)$", "", title)
            deck = ""
            score += 12
        if re.search(
            r"\b(Hormuz|Taiwan|Kyiv|artificial intelligence|export controls?|Nvidia|OpenAI|Anthropic|robotics|model release|GPT|inflation|Nifty|GDP|warship)\b",
            title,
            re.I,
        ):
            score += 5
        if title.endswith("?") or " - " in title and "analyst" in title.lower():
            score -= 9
        if (
            desk == "India"
            and "India" not in title
            and not re.search("rupee|Nifty|Sensex|RBI", title, re.I)
        ):
            score -= 12
        stories.append(
            dict(
                title=title,
                url=link,
                source=source,
                topics=topics,
                stamp=stamp.isoformat(),
                summary=deck[:700],
                score=round(score, 2),
            )
        )
    return stories


def tokens(title):
    return {
        w.rstrip("s")
        for w in re.findall("[a-z]{4,}", title.lower())
        if w
        not in (
            "with",
            "after",
            "from",
            "under",
            "says",
            "over",
            "more",
            "will",
            "this",
            "that",
            "have",
            "what",
            "into",
            "they",
            "their",
            "than",
            "could",
            "amid",
            "warns",
        )
    }


def similar(a, b):
    if a["url"] == b["url"]:
        return True
    t, u = tokens(a["title"]), tokens(b["title"])
    return len(t & u) >= max(3, min(len(t), len(u)) * 0.5)


def collect(now, old):
    items = []
    ok = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(parse_feed, f, now): f for f in FEEDS}
        for future in as_completed(futures):
            try:
                batch = future.result()
                if batch:
                    ok.append(futures[future][2])
                items.extend(batch)
            except (
                subprocess.SubprocessError,
                ET.ParseError,
                ValueError,
                OSError,
            ) as e:
                print(f"Feed unavailable: {futures[future][0]} ({type(e).__name__})")
    if not items:
        raise RuntimeError("Feeds unavailable. Kept previous edition.")
    fresh = {s["url"] for s in items}
    for s in old:
        age = (now - datetime.fromisoformat(s["stamp"])).total_seconds() / 3600
        if s["url"] not in fresh and age < 72:
            items.append(dict(s, score=min(s["score"], -age * 0.75)))
    ranked = sorted(
        items, key=lambda s: (s["score"], s["stamp"], s["url"]), reverse=True
    )
    selected = []
    for s in ranked:
        if not any(similar(s, other) for other in selected):
            selected.append(s)
    return selected, len(ok)


def curate(items):
    def pick(topic, selected, home=False):
        options = []
        for story in items:
            if topic not in story["topics"] or any(similar(story, x) for x in selected):
                continue
            if home and "India" in story["topics"] and topic != "India":
                continue
            score = story["score"] - 4 * sum(
                x["source"] == story["source"] for x in selected
            )
            score -= 5 * sum(
                len(tokens(story["title"]) & tokens(x["title"])) for x in selected
            )
            if (
                topic == "Conflict"
                and "Cuba" in story["topics"]
                and any("Cuba" in x["topics"] for x in selected)
            ):
                continue
            if topic == "Markets" and "India" in story["topics"]:
                continue
            if topic == "Markets" and re.search(
                r"stocks?|Wall Street|Nasdaq|Fed|futures|Treasury|S&P",
                story["title"],
                re.I,
            ):
                score += 8
            if topic == "AI" and re.search(
                "agent|model|Anthropic|OpenAI|Google|Gemini|DeepMind|Claude|GPT",
                story["title"],
                re.I,
            ):
                score += 10
            if len(story["title"]) > 94:
                score -= 5
            options.append((score, story))
        if options:
            selected.append(dict(max(options, key=lambda x: x[0])[1], desk=topic))

    wire = []
    for topic in [
        "AI",
        "Trade",
        "Markets",
        "Conflict",
        "AI",
        "India",
        "AI",
        "Conflict",
    ]:
        pick(topic, wire, True)
    for s in items:
        if len(wire) >= 8:
            break
        if not any(similar(s, other) for other in wire):
            wire.append(dict(s, desk=s["topics"][0]))
    # Give a major AI or US story the lead. Keep the rest chronological.
    lead = max(
        wire,
        key=lambda s: s["score"]
        + (9 if s["desk"] == "AI" else 0)
        + (5 if "Cuba" in s["topics"] else 0)
        - 7 * (len(s["title"]) > 110),
    )
    wire.remove(lead)
    sections = {"Wire": [lead] + sorted(wire, key=lambda s: s["stamp"], reverse=True)}
    for key, count in [
        ("AI", 4),
        ("Markets", 2),
        ("Conflict", 5),
        ("Trade", 5),
        ("India", 5),
        ("Cuba", 5),
    ]:
        rows = []
        for _ in range(count):
            pick(key, rows)
        sections[key] = sorted(rows, key=lambda s: s["stamp"], reverse=True)
    return sections
