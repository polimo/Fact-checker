# 🔍 OSINT Claim Aggregator

A multi-source OSINT tool that collects, filters, clusters, and scores factual claims about any topic from Wikipedia, arXiv, Reddit, and Google search.

---

## What It Does

You give it a phrase or topic. It searches across multiple sources, pulls out sentences that look like factual claims, groups similar ones together, and scores each group by how many independent sources back it up. Think of it as a lightweight, automated research pipeline.

```
Look something up: black holes
Please wait...

=== RAW CLAIMS ===
[wiki] A black hole is a region of spacetime where gravity is so strong...
[arxiv] We present observational evidence of a supermassive black hole...

=== CLAIM GROUPS ===
Score: 2.47 | Size: 3 | Sources: arxiv, wiki
Main : A black hole is a region where gravity prevents even light from escaping.
  - [wiki] A black hole is a region of spacetime where gravity is so strong...
  - [arxiv] We present observational evidence of a supermassive black hole...
```

---

## Pipeline Overview

```
User Input
    │
    ├──▶ Wikipedia      (encyclopedic summary)
    ├──▶ arXiv          (academic paper abstracts)
    ├──▶ Reddit         (community discussion via PullPush API)
    └──▶ Google Dorks   (targeted web search patterns)
         │
         ▼
   Sentence Extraction
         │
         ▼
   Filter & Classify
   (remove noise, opinions, short/weak sentences)
         │
         ▼
   Deduplicate
         │
         ▼
   Cluster Similar Claims
   (SequenceMatcher, threshold = 0.72)
         │
         ▼
   Score Each Cluster
   (source weight + diversity bonus)
         │
         ▼
   Ranked Output
```

---

## Source Weights

Each source is weighted by how credible and formal it is:

| Source       | Weight | Why |
|--------------|--------|-----|
| arXiv        | 1.00   | Peer-reviewed academic papers |
| Wikipedia    | 0.90   | Encyclopedic, well-cited |
| Google Dorks | 0.60   | Mixed quality web results |
| Reddit       | 0.30   | Community discussion, often informal |

---

## Installation

**Requirements:** Python 3.8+

```bash
git clone https://github.com/yourusername/osint-claim-aggregator.git
cd osint-claim-aggregator
pip install -r requirements.txt
```

**requirements.txt:**
```
httpx
wikipedia-api
googlesearch-python
```

---

## Usage

```bash
python main.py
```

You'll be prompted to enter a topic:

```
Look something up: quantum entanglement
Please wait...
```

The tool will then print three sections:

- **RAW CLAIMS** — every extracted factual sentence, tagged by source
- **GOOGLE DORK HITS** — URLs and snippets from targeted search queries
- **CLAIM GROUPS** — clustered and scored groups of similar claims

---

## How Scoring Works

Each cluster of similar claims gets a score calculated as:

```
score = sum(source weights) + (0.12 × number of unique sources) + (0.05 × cluster size)
```

A higher score means more sources agree on that claim. Clusters backed by both arXiv and Wikipedia score significantly higher than those only seen on Reddit.

---

## Filtering Logic

Before clustering, every extracted sentence goes through three filters:

1. **Length check** — must be at least 6 words and 25 characters
2. **Noise filter** — sentences with informal language (`lol`, `wtf`, etc.) are dropped
3. **Opinion filter** — sentences containing `I think`, `probably`, `in my opinion`, etc. are classified as opinions and excluded from the factual pipeline

---

## Google Dorking

The tool runs 7 dork templates per query to find relevant content across the web:

```
"<phrase>"
intitle:"<phrase>"
inurl:"<phrase>"
filetype:pdf "<phrase>"
site:reddit.com "<phrase>"
site:github.com "<phrase>"
"<phrase>" filetype:txt OR filetype:log
```

> ⚠️ Google may rate-limit aggressive dorking. The tool uses a 2-second sleep between queries. If you hit blocks, increase `sleep_interval` in `get_google_dorks()`.

---

## Known Limitations

- **No contradiction detection** — the tool finds agreement across sources, but doesn't flag when sources disagree.
- **Scoring favors quantity** — a cluster of 5 low-weight Reddit comments can outscore a single arXiv abstract. This is a known trade-off.
- **PullPush.io reliability** — the Reddit API endpoint used (`api.pullpush.io`) can be intermittently unavailable.
- **`classify_sentence` is binary** — sentences are either "opinion" or "fact". There's no neutral/uncertain category yet.
- **Not a fact-checker** — this tool aggregates and surfaces claims; it does not verify them against ground truth.

---

## Project Structure

```
osint-claim-aggregator/
│
├── main.py               # Entry point and full pipeline
├── requirements.txt      # Python dependencies
└── README.md             # This file
```

---

## Potential Improvements

- [ ] Add contradiction detection between clusters
- [ ] Replace `googlesearch` with a proper Search API (SerpAPI, Brave Search)
- [ ] Use sentence embeddings (e.g. `sentence-transformers`) for smarter clustering
- [ ] Add a neutral/uncertain claim classification tier
- [ ] Export results to JSON or CSV
- [ ] Add a confidence threshold flag via CLI argument

---

## License

MIT License. Do whatever you want with it, just don't use it to be annoying.
