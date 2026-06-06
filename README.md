# COS Output Checker

A miniature AI output reliability checker built for the Protofine.ai Backend Engineering Internship task.

It accepts a piece of AI-generated text via a REST API and returns a structured verdict on whether it can be trusted — **clean**, **review**, or **suspicious** — along with which checks fired and why.

---

## Quickstart

### Run locally

```bash
# 1. Clone and enter the repo
git clone <your-repo-url>
cd cos_checker

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
uvicorn main:app --reload
```

The API is now live at `http://localhost:8000`.

### Run with Docker

```bash
docker build -t cos-checker .
docker run -p 8000:8000 cos-checker
```

### Run tests

```bash
pytest tests/ -v
```

---

## API

### `POST /check`

**Request**
```json
{
  "text": "According to Smith et al. (2021), it might possibly improve outcomes by 47.3%, though results could be uncertain. Studies show proven results: https://fake-study.com. This is always effective yet may not work in some cases and is unproven in children. The increase affected 1,200,000 people and saved 2.5 billion dollars."
}
```

**Response**
```json
{
  "verdict": "suspicious",
  "checks": [
    {
      "check": "hedging_language",
      "fired": true,
      "reason": "Found 5 distinct hedging/uncertainty phrase(s): might, possibly, may, could, uncertain."
    },
    {
      "check": "phantom_citations",
      "fired": true,
      "reason": "Contains 1 citation-like pattern(s) that cannot be verified inline: ['Smith et al. (2021)']."
    },
    {
      "check": "overconfident_precision",
      "fired": true,
      "reason": "Contains 3 specific numerical claim(s) with no cited source: ['', '', 'billion']."
    },
    {
      "check": "internal_contradiction",
      "fired": true,
      "reason": "Detected 2 potentially contradictory claim pair(s): [('is always', 'might'), ('proven', 'unproven')]."
    },
    {
      "check": "unverifiable_urls",
      "fired": true,
      "reason": "Contains 1 URL(s) paired with 3 confident claim(s). URLs may be hallucinated and cannot be verified at inference time."
    }
  ],
  "summary": "5/5 checks fired."
}
```

**Verdict logic:**
- `0` checks fired → `clean`
- `1` check fired → `review`
- `2+` checks fired → `suspicious`

### `GET /health`

Returns `{"status": "ok"}`.

Interactive docs: `http://localhost:8000/docs`

---

## The Five Checks

### 1. `hedging_language`

**What it detects:** High density of uncertainty markers — *might, could, possibly, perhaps, likely, unclear, some argue*, etc.

**Why it matters:** A well-grounded AI response uses hedging sparingly and only where genuinely appropriate. When a model doesn't know something, it doesn't stop generating — it hedges. Three or more distinct hedging signals in a single response is a reliable indicator that the model is guessing rather than knowing.

**Threshold:** ≥3 unique hedging phrases.

---

### 2. `phantom_citations`

**What it detects:** Citation-style patterns — `Author et al. (YEAR)`, `a 2021 study by...`, `[1]`, DOI-like strings, `research published in Journal`.

**Why it matters:** This is one of the most dangerous failure modes in LLMs. Models are trained on academic text and have learned to *mimic* citation formats. The references they generate look real but are often entirely fabricated. The presence of any citation pattern is a trust risk because it cannot be verified inline — it requires external lookup.

**Threshold:** Any match fires the check.

---

### 3. `overconfident_precision`

**What it detects:** Multiple bare specific numerical claims — percentages, large formatted numbers (1,200,000), and magnitude phrases (2.5 billion) — without an attributed source.

**Why it matters:** Precision creates false authority. A model saying "approximately half" is less dangerous than one saying "47.3%." Specific numbers feel verifiable, so users trust them more — but they are often confabulated. Multiple such claims in one response, unattributed, is a strong hallucination signal.

**Threshold:** ≥3 numerical claims.

---

### 4. `internal_contradiction`

**What it detects:** Pairs of semantically opposite claims within the same text — e.g., "proven" vs "unproven", "increased" vs "decreased", "safe" vs "dangerous", "always" vs "may not".

**Why it matters:** LLMs generate text token-by-token without a global consistency check. It is entirely possible for a model to assert X in paragraph one and ¬X in paragraph three without any mechanism to catch it. When two or more contradiction pairs appear together, the model has clearly not maintained a coherent internal state — a core reliability failure.

**Threshold:** ≥2 contradictory pairs.

---

### 5. `unverifiable_urls`

**What it detects:** A URL in the text combined with confident-claim language (*studies show, proven, confirmed, according to, research shows*).

**Why it matters:** Models hallucinate URLs. A bare URL is annoying but identifiable. A URL paired with confident sourcing language ("studies show — see https://...") is actively misleading because it implies evidence has been checked. This combination is a high-risk pattern for users who won't actually click and verify.

**Threshold:** At least one URL + at least one confidence marker.

---

## Key Design Decisions

**Regex-only, zero external dependencies.** I deliberately avoided calling another LLM to check the first LLM — that's expensive, slow, and circular. These five checks run in microseconds using pure Python. The philosophy aligns with Protofine's own "~1ms heuristic check" approach described on their site.

**Five checks, not three.** The task required a minimum of three. I added two more because they cover distinct failure modes that aren't redundant: contradiction is structural, unverifiable URLs are adversarial/trust signals.

**Verdict bucketing.** One fired check → `review` (not `suspicious`), because a single hedge or one citation doesn't mean the text is wrong — it means a human should look. Two or more fired checks → `suspicious`. This reduces false positives while preserving signal.

**No ML model.** For a miniature checker with zero infra, pattern-based heuristics are appropriate. A production COS would layer semantic similarity, cross-reference lookup, and LLM-as-judge on top.

---

## Where AI Gave Weak Output (and What I Fixed)

During development I used AI assistance for boilerplate. The weak spots I caught:

1. **Contradiction patterns were too naive.** An early version flagged any text containing both "safe" and "unsafe" — which fires on "this is safe, not unsafe." I refined the patterns to require both terms to appear as independent positive assertions, not as a direct negation of each other.

2. **Hedging threshold was too low.** Initially set to 1, which fired on almost everything. Even factual text uses hedging appropriately ("the drug may interact with..."). Raising the threshold to 3 distinct unique phrases reduced false positives significantly.

3. **The citation check initially only caught `et al.` patterns.** AI-generated text uses many other citation styles. I extended it to cover year + study, bracketed numbers, and DOI fragments.

---

## Project Structure

```
cos_checker/
├── main.py           # FastAPI app and endpoint
├── checkers.py       # All five check implementations
├── requirements.txt
├── Dockerfile
└── tests/
    └── test_checkers.py
```
