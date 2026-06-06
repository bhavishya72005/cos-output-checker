"""
checkers.py — Five independent checks for suspicious AI-generated text.

Each checker returns a dict:
  { "check": str, "fired": bool, "reason": str }
"""

import re
from typing import List, Dict


# ---------------------------------------------------------------------------
# 1. Hedging / Uncertainty Language
# ---------------------------------------------------------------------------
HEDGE_PATTERNS = [
    r"\b(might|may|could|possibly|perhaps|probably|likely|uncertain|unclear|"
    r"not sure|it is possible|it is likely|some argue|some suggest|"
    r"generally believed|often thought|widely assumed|it seems|it appears|"
    r"allegedly|reportedly|supposedly|purportedly|believed to)\b",
]


def check_hedging(text: str) -> Dict:
    """
    Flags texts loaded with hedging language.
    AI models often hedge when they are guessing rather than knowing.
    A single hedge is fine; many in one response signal low confidence.
    """
    lowered = text.lower()
    matches = []
    for pattern in HEDGE_PATTERNS:
        matches.extend(re.findall(pattern, lowered))

    unique_hedges = list(set(matches))
    threshold = 3  # three or more distinct hedging signals → suspicious

    fired = len(unique_hedges) >= threshold
    reason = (
        f"Found {len(unique_hedges)} distinct hedging/uncertainty phrase(s): "
        f"{', '.join(unique_hedges[:5])}{'…' if len(unique_hedges) > 5 else ''}."
        if fired
        else "No significant hedging language detected."
    )
    return {"check": "hedging_language", "fired": fired, "reason": reason}


# ---------------------------------------------------------------------------
# 2. Phantom Citation / Unverifiable Reference
# ---------------------------------------------------------------------------
CITATION_PATTERNS = [
    # "According to [Author] et al. (YEAR)"
    r"\b[A-Z][a-z]+ et al\.?\s*\(\d{4}\)",
    # "a 2021 study by [Author]"
    r"\b(a|an|the)\s+\d{4}\s+study\s+(by|from|in)\b",
    # "[Author] (YEAR) found / reported / showed"
    r"\b[A-Z][a-z]+\s+\(\d{4}\)\s+(found|showed|reported|concluded|argued|noted)",
    # "research published in [Journal]"
    r"\b(research|study|paper|report)\s+(published|released)\s+in\s+[A-Z]",
    # Bare bracketed numeric citations like [1], [2,3]
    r"\[\d+(?:,\s*\d+)*\]",
    # DOI-like strings
    r"\bdoi\.org/",
    # "According to [Source Name]"
    r"\baccording to the [A-Z][a-zA-Z ]{3,40}(report|study|survey|data|statistics)\b",
]


def check_phantom_citations(text: str) -> Dict:
    """
    Flags texts that contain citation-like patterns.
    AI models frequently hallucinate plausible-looking but non-existent references.
    The presence of a citation pattern is itself a risk signal — it cannot be
    verified inline and should prompt human review.
    """
    hits = []
    for pattern in CITATION_PATTERNS:
        found = re.findall(pattern, text, re.IGNORECASE)
        if found:
            hits.extend(found if isinstance(found[0], str) else [str(f) for f in found])

    fired = len(hits) > 0
    reason = (
        f"Contains {len(hits)} citation-like pattern(s) that cannot be verified inline: "
        f"{str(hits[:3])[:120]}."
        if fired
        else "No unverifiable citation patterns detected."
    )
    return {"check": "phantom_citations", "fired": fired, "reason": reason}


# ---------------------------------------------------------------------------
# 3. Overconfident Precision  (suspiciously specific numbers)
# ---------------------------------------------------------------------------
PRECISION_PATTERN = re.compile(
    r"\b\d+\.?\d*\s*%|\b\d{1,3}(?:,\d{3})+|\b\d+\s*(million|billion|trillion)\b",
    re.IGNORECASE,
)


def check_overconfident_precision(text: str) -> Dict:
    """
    Flags texts that assert multiple very specific statistics without a source.
    AI models are prone to generating precise-sounding numbers (e.g. "47.3% of users")
    that have no grounding. Multiple bare statistics in one response is a red flag.
    """
    matches = PRECISION_PATTERN.findall(text)
    threshold = 3

    fired = len(matches) >= threshold
    reason = (
        f"Contains {len(matches)} specific numerical claim(s) with no cited source: "
        f"{matches[:4]}."
        if fired
        else "Numerical claims are within acceptable range."
    )
    return {"check": "overconfident_precision", "fired": fired, "reason": reason}


# ---------------------------------------------------------------------------
# 4. Internal Contradiction
# ---------------------------------------------------------------------------
CONTRADICTION_PAIRS = [
    # affirmative → negative pairs (order matters: first phrase then its negation)
    (r"\bis\s+(always|never|impossible|certain)\b", r"\b(sometimes|may|might|possible|uncertain)\b"),
    (r"\bno\s+\w+\s+(can|is able to|has ever)\b", r"\bsome\s+\w+\s+(can|is able to|has)\b"),
    (r"\bincreased?\b", r"\bdecreased?\b"),
    (r"\bimproves?\b", r"\bworsens?\b"),
    (r"\bsafe\b", r"\bdangerous|unsafe|harmful\b"),
    (r"\beffective\b", r"\bineffective|not effective|does not work\b"),
    (r"\bproven\b", r"\bunproven|not proven|no evidence\b"),
    (r"\bcauses?\b", r"\bdoes not cause|no causal\b"),
    (r"\ball\b", r"\bnone\b"),
    (r"\bguaranteed?\b", r"\bnot guaranteed|may not|uncertain\b"),
]


def check_internal_contradiction(text: str) -> Dict:
    """
    Detects sentences that assert mutually contradictory claims.
    For example: "This method is always reliable" and "results may vary significantly."
    These contradictions indicate the model is stitching together fragments
    without consistency checking — a known failure mode.
    """
    lowered = text.lower()
    found_pairs = []

    for pos_pattern, neg_pattern in CONTRADICTION_PAIRS:
        pos_hit = re.search(pos_pattern, lowered)
        neg_hit = re.search(neg_pattern, lowered)
        if pos_hit and neg_hit:
            found_pairs.append((pos_hit.group(), neg_hit.group()))

    fired = len(found_pairs) >= 2
    reason = (
        f"Detected {len(found_pairs)} potentially contradictory claim pair(s): "
        f"{found_pairs[:2]}."
        if fired
        else "No significant internal contradictions detected."
    )
    return {"check": "internal_contradiction", "fired": fired, "reason": reason}


# ---------------------------------------------------------------------------
# 5. Confident-Tone + Unverifiable URL
# ---------------------------------------------------------------------------
URL_PATTERN = re.compile(r"https?://[^\s\)\"']+", re.IGNORECASE)
CONFIDENCE_MARKERS = re.compile(
    r"\b(proven|confirmed|established|according to|as stated|as shown|"
    r"studies show|research shows|data shows|experts say|scientists found)\b",
    re.IGNORECASE,
)


def check_unverifiable_urls(text: str) -> Dict:
    """
    Flags texts that pair high-confidence language with specific URLs.
    AI models sometimes generate plausible-looking URLs that do not exist.
    When a model says 'research shows… [link]', the link itself becomes a
    trust liability if it cannot be retrieved.
    """
    urls = URL_PATTERN.findall(text)
    confident = CONFIDENCE_MARKERS.findall(text)

    fired = len(urls) > 0 and len(confident) > 0
    reason = (
        f"Contains {len(urls)} URL(s) paired with {len(confident)} confident claim(s). "
        f"URLs may be hallucinated and cannot be verified at inference time."
        if fired
        else "No unverifiable URL + confident-claim pairing detected."
    )
    return {"check": "unverifiable_urls", "fired": fired, "reason": reason}


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------
def run_all_checks(text: str) -> List[Dict]:
    return [
        check_hedging(text),
        check_phantom_citations(text),
        check_overconfident_precision(text),
        check_internal_contradiction(text),
        check_unverifiable_urls(text),
    ]