import re
import httpx
import wikipediaapi
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from collections import defaultdict
from googlesearch import search
PHRASE = input("Look something up: ").strip()
print("Please wait...")
SOURCE_WEIGHTS = {
    "wiki": 0.90,
    "arxiv": 1.00,
    "google_dork": 0.60,
    "reddit": 0.30
}
OPINION_MARKERS = {
    "i think", "i feel", "i believe", "maybe", "probably", 
    "should",  "in my opinion", "imo", "imho"
}
NOISE_MARKERS = {
    "lol", "lmao", "bro", "wtf", "xd", "tf", "fuck", "shit"
}


def normalize_text(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[“”\"']", "", text)
    return text


def split_sentences(text: str):
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def classify_sentence(sentence: str) -> str:
    s = normalize_text(sentence)

    if any(marker in s for marker in OPINION_MARKERS):
        return "opinion"

    return "fact"


def is_likely_claim(sentence: str) -> bool:
    s = normalize_text(sentence)

    if len(sentence.split()) < 6:
        return False

    if len(sentence) < 25:
        return False

    if any(marker in s for marker in NOISE_MARKERS):
        return False
    if "?" in sentence:
        return False

    return True


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def get_reddit_search(base_url, phrase):
    endpoint = "/reddit/search/comment/"
    params = {"q": phrase, "size": 5}

    try:
        with httpx.Client(base_url=base_url, timeout=20.0, follow_redirects=True) as cl:
            r = cl.get(endpoint, params=params)
            r.raise_for_status()

            data = r.json()
            raw_data = data.get("data", [])

            comments = []
            for item in raw_data:
                body = item.get("body")
                if body:
                    comments.append(body)

            return comments

    except Exception as e:
        print(f"[Reddit error] {e}")
        return []


def get_wiki_search(wiki, phrase):
    try:
        page_py = wiki.page(phrase)
        if page_py.exists():
            return {
                "title": page_py.title,
                "summary": page_py.summary[:500]
            }
        return {"Wiki": "No page found."}
    except Exception as e:
        print(f"[Wiki error] {e}")
        return {"Wiki": "No page found."}

def get_paper_research(base_url, phrase):
    formatted_phrase = phrase.replace(" ", "+")
    query_url = f"{base_url}all:{formatted_phrase}&max_results=5"

    try:
        with httpx.Client(timeout=20.0, follow_redirects=True) as cl:
            r = cl.get(query_url)
            r.raise_for_status()

            root = ET.fromstring(r.text)
            ns = {"atom": "http://www.w3.org/2005/Atom"}

            paper_summaries = []
            for entry in root.findall("atom:entry", ns):
                summary = entry.find("atom:summary", ns)
                if summary is not None and summary.text:
                    clean_summary = summary.text.replace("\n", " ").strip()
                    paper_summaries.append(clean_summary)

            return paper_summaries

    except Exception as e:
        print(f"[arXiv error] {e}")
        return []


def get_google_dorks(phrase):
    dork_templates = [
        f'"{phrase}"',
        f'intitle:"{phrase}"',
        f'inurl:"{phrase}"',
        f'filetype:pdf "{phrase}"',
        f'site:reddit.com "{phrase}"',
        f'site:github.com "{phrase}"',
        f'"{phrase}" filetype:txt OR filetype:log',
    ]

    results = []
    seen_urls = set()

    for query in dork_templates:
        try:
            for result in search(query, num_results=3, advanced=True, sleep_interval=2):
                url = getattr(result, "url", None)
                description = getattr(result, "description", None)

                if not url or url in seen_urls:
                    continue

                seen_urls.add(url)

                if description:
                    results.append({
                        "dork": query,
                        "url": url,
                        "snippet": description.strip()
                    })

        except Exception as e:
            print(f"[Dork error] Query '{query}' failed: {e}")

    return results
def extract_claims(texts, source):
    claims = []

    for text in texts:
        if not text:
            continue

        for sentence in split_sentences(text):
            if not is_likely_claim(sentence):
                continue

            claim_type = classify_sentence(sentence)

            claims.append({
                "claim": sentence.strip(),
                "norm": normalize_text(sentence),
                "source": source,
                "type": claim_type,
                "weight": SOURCE_WEIGHTS.get(source, 0.5)
            })

    return claims
def clean_claims(claims):
    seen = set()
    clean = []

    for c in claims:
        key = c["norm"]
        if key not in seen:
            seen.add(key)
            clean.append(c)

    return clean
def cluster_claims(claims, threshold=0.72):
    clusters = []

    for claim in claims:
        placed = False

        for cluster in clusters:
            rep = cluster[0]["claim"]
            score = similarity(claim["claim"], rep)

            if score >= threshold:
                cluster.append(claim)
                placed = True
                break

        if not placed:
            clusters.append([claim])

    return clusters


def score_cluster(cluster):
    base = 0.0
    sources = set()

    for c in cluster:
        sources.add(c["source"])
        base += c["weight"]

    source_bonus = 0.12 * len(sources)
    diversity_bonus = 0.05 * len(cluster)

    return round(base + source_bonus + diversity_bonus, 2)


def cluster_label(cluster):
    best = max(cluster, key=lambda c: (len(c["claim"]), c["weight"]))
    return best["claim"]


def main():
    wiki = wikipediaapi.Wikipedia(user_agent="Osint test", language="en")

    reddit_comments = get_reddit_search("https://api.pullpush.io", PHRASE)
    wiki_info = get_wiki_search(wiki, PHRASE)
    researches = get_paper_research("https://export.arxiv.org/api/query?search_query=", PHRASE)
    dork_results = get_google_dorks(PHRASE)

    all_claims = []

    all_claims += extract_claims(reddit_comments or [], "reddit")

    if researches:
        all_claims += extract_claims(researches, "arxiv")

    if "summary" in wiki_info:
        all_claims += extract_claims([wiki_info["summary"]], "wiki")

    if dork_results:
        all_claims += extract_claims([r["snippet"] for r in dork_results], "google_dork")
    all_claims = [c for c in all_claims if c["type"] == "fact"]
    all_claims = clean_claims(all_claims)

    print("\n=== RAW CLAIMS ===\n")
    if not all_claims:
        print("No usable claims found.")
    else:
        for c in all_claims:
            print(f"[{c['source']}] {c['claim']}")

    print("\n=== GOOGLE DORK HITS ===\n")
    if not dork_results:
        print("No dork hits found.")
    else:
        for r in dork_results:
            print(f"Dork : {r['dork']}")
            print(f"URL  : {r['url']}")
            print(f"Snip : {r['snippet']}\n")

    clusters = cluster_claims(all_claims, threshold=0.72)

    ranked = []
    for cluster in clusters:
        if len(cluster) == 0:
            continue
        ranked.append({
            "label": cluster_label(cluster),
            "score": score_cluster(cluster),
            "size": len(cluster),
            "sources": sorted(set(c["source"] for c in cluster)),
            "claims": cluster
        })

    ranked.sort(key=lambda x: x["score"], reverse=True)

    print("\n=== CLAIM GROUPS ===\n")
    if not ranked:
        print("No grouped claims found.")
    else:
        for group in ranked:
            print(f"Score: {group['score']} | Size: {group['size']} | Sources: {', '.join(group['sources'])}")
            print(f"Main : {group['label']}")
            for item in group["claims"]:
                print(f"  - [{item['source']}] {item['claim']}")
            print()

    print("\n=== POTENTIAL SUPPORT / MATCHES ===\n")
    if len(ranked) < 2:
        print("Not enough claims to compare.")
    else:
        for group in ranked[:10]:
            if len(group["claims"]) > 1:
                print(f"[{group['score']}] {group['label']}")
                print(f"Sources: {', '.join(group['sources'])}")
                print()

if __name__ == "__main__":
    main()