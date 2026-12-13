"""Firstlight: pulls RSS feeds, ranks stories by your interests, writes docs/news.json."""
import os, json, re, html, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

cfg = json.load(open("config.json"))
now = datetime.now(timezone.utc)
cutoff = now - timedelta(hours=cfg["max_age_hours"])
STOP = set("the a an and or of to in on for with from as at by is are was were be this that it its after over new says".split())

def when(s):
    for f in (parsedate_to_datetime, lambda x: datetime.fromisoformat(x.replace("Z", "+00:00"))):
        try:
            d = f(s.strip())
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            pass
    return None

def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()

def read(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Firstlight/1.0"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=20).read())
    src = clean(next((e.text for e in root.iter() if e.tag.split("}")[-1] == "title"), url))
    out = []
    for el in root.iter():
        if el.tag.split("}")[-1] not in ("item", "entry"):
            continue
        f = {}
        for c in el:
            k = c.tag.split("}")[-1]
            f[k] = c.get("href") or c.text or "" if k == "link" else c.text or ""
        d = when(f.get("pubDate") or f.get("published") or f.get("updated") or "")
        if d and d >= cutoff and f.get("title") and f.get("link"):
            summ = clean(f.get("description") or f.get("summary"))
            out.append({"title": clean(f["title"]), "link": f["link"].strip(), "source": src,
                        "summary": summ[:220] + ("…" if len(summ) > 220 else ""), "published": d.isoformat()})
    return out

def load(urls):
    items = []
    for u in urls:
        try:
            items += read(u)
        except Exception as e:
            print("skipped", u, e)
    return items

def hits(text, kws):
    return sum(1 for k in kws if re.search(r"\b" + re.escape(k) + r"\b", text, re.I))

def words(t):
    return {w for w in re.findall(r"[a-z]{4,}", t.lower()) if w not in STOP}

used, sections = set(), []
pool = {i["link"]: i for i in load(cfg["interest_feeds"] + cfg["world_feeds"])}.values()
scored = {name: [] for name in cfg["interests"]}
for it in pool:
    best = max(((2 * hits(it["title"], kws) + hits(it["summary"], kws), n) for n, kws in cfg["interests"].items()))
    if best[0] > 0:
        scored[best[1]].append((best[0], it))
for name, rows in scored.items():
    rows.sort(key=lambda r: (r[0], r[1]["published"]), reverse=True)
    picks = [r[1] for r in rows[: cfg["per_interest"]]]
    used |= {p["link"] for p in picks}
    if picks:
        sections.append({"title": name, "items": picks})

world = [i for i in load(cfg["world_feeds"]) if i["link"] not in used]
ws = [words(i["title"]) for i in world]
ranked = []
for n, it in enumerate(world):
    seen_in = {world[m]["source"] for m in range(len(world)) if m != n and ws[n] and len(ws[n] & ws[m]) / len(ws[n] | ws[m]) > 0.3}
    ranked.append((3 * len(seen_in) + 2 * hits(it["title"], cfg["urgent_words"]), it["published"], it))
ranked.sort(key=lambda r: r[:2], reverse=True)
important = []
for _, _, it in ranked:
    if it["link"] not in {x["link"] for x in important} and not any(len(words(it["title"]) & words(x["title"])) > 3 for x in important):
        important.append(it)
    if len(important) == cfg["important_count"]:
        break

os.makedirs("docs", exist_ok=True)
json.dump({"generated": now.isoformat(), "important": important, "sections": sections},
          open("docs/news.json", "w"), ensure_ascii=False, indent=1)
print("sections:", [(s["title"], len(s["items"])) for s in sections], "important:", len(important))
