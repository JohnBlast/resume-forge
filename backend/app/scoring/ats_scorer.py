"""ATS scorer — spaCy keyword extraction from JD, TF-IDF matching against resume content."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import spacy
from sklearn.feature_extraction.text import TfidfVectorizer

if TYPE_CHECKING:
    pass

_nlp = None

# Stop words and generic filler — focus on application-relevant keywords only
_STOP_WORDS = frozenset({
    # Articles, conjunctions, prepositions
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "was", "are", "were", "been",
    "be", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "must", "shall", "can", "need",
    # Pronouns and determiners
    "his", "her", "who", "you", "this", "that", "them", "their", "they",
    "we", "our", "us", "it", "its", "she", "he", "what", "which", "when",
    "where", "how", "why", "something", "anything", "everything", "someone",
    # Generic job-posting filler (not skills/qualifications)
    "team", "work", "experience", "role", "ability", "strong", "good",
    "fundamentals", "fundamental", "deep", "various", "certain", "many",
    "same", "such", "other", "another", "both", "each", "every",
    "like", "looking", "requires", "things", "way", "ways",
})


def _is_noise_token(text: str) -> bool:
    """Filter out contraction fragments, very short tokens, and non-keyword noise."""
    t = text.lower().strip()
    if not t or len(t) < 2:
        return True
    if len(t) == 2 and not t.isalpha():
        return True
    if "'" in t or t in ("nt", "n't", "s", "t", "re", "ve", "d", "ll"):
        return True
    if t in _STOP_WORDS:
        return True
    return False


def _get_nlp():
    global _nlp
    if _nlp is None:
        _nlp = spacy.load("en_core_web_sm")
    return _nlp


def _extract_keywords(text: str, top_n: int = 50) -> list[str]:
    """Extract application-relevant keywords from JD (skills, tech, qualifications)."""
    if not text or len(text.strip()) < 20:
        return []

    nlp = _get_nlp()
    doc = nlp(text.lower())

    keywords = []
    seen: set[str] = set()

    # Named entities (ORG, PRODUCT, GPE, etc.)
    for ent in doc.ents:
        if ent.label_ in ("ORG", "PRODUCT", "GPE", "WORK_OF_ART", "LANGUAGE"):
            kw = ent.text.lower().replace(" ", "_")
            if not _is_noise_token(kw.replace("_", "")) and kw not in seen:
                keywords.append(kw)
                seen.add(kw)

    # Noun chunks — use spaCy tokens to respect is_stop and avoid contraction fragments
    for chunk in doc.noun_chunks:
        for token in chunk:
            if token.is_stop or token.is_punct:
                continue
            t = token.lemma_.lower()
            if _is_noise_token(t) or t in seen:
                continue
            keywords.append(t)
            seen.add(t)

    # Single tokens (nouns, proper nouns only, skip stop words)
    for token in doc:
        if token.pos_ not in ("NOUN", "PROPN") or token.is_stop:
            continue
        t = token.lemma_.lower()
        if _is_noise_token(t) or t in seen:
            continue
        keywords.append(t)
        seen.add(t)

    return keywords[:top_n] if keywords else []


def _compute_tfidf_keywords(texts: list[str], max_features: int = 100) -> list[str]:
    """Get top TF-IDF terms; post-filter to application-relevant keywords only."""
    if not texts:
        return []

    # Use sklearn english stop words + our custom list
    from sklearn.feature_extraction import text as sklearn_text
    stop_words = list(sklearn_text.ENGLISH_STOP_WORDS) + list(_STOP_WORDS)

    vectorizer = TfidfVectorizer(
        max_features=max_features,
        stop_words=stop_words,
        ngram_range=(1, 2),
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9_-]{1,}\b",
    )
    try:
        vectorizer.fit(texts)
    except ValueError:
        return []
    raw = list(vectorizer.get_feature_names_out())
    return [kw for kw in raw if not _is_noise_token(kw)]


@dataclass
class ATSResult:
    score: int
    matched_keywords: list[str]
    missing_keywords: list[str]
    keyword_locations: dict[str, list[str]] | None = None
    keyword_score: int | None = None
    semantic_score: int | None = None
    final_score: int | None = None


_embed_model = None


def _get_sentence_embedding_model():
    global _embed_model
    if _embed_model is None:
        from sentence_transformers import SentenceTransformer

        _embed_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embed_model


def _cosine_sim(a, b) -> float:
    import numpy as np

    denom = (np.linalg.norm(a) * np.linalg.norm(b)) + 1e-9
    return float(np.dot(a, b) / denom)


def _embed_texts(model, texts: list[str]):
    """Encode; returns numpy array shape (n, dim). Empty inputs return None."""
    import numpy as np

    clean = [(t or "").strip()[:8000] for t in texts]
    if not any(clean):
        return None
    return np.array(model.encode(clean, convert_to_numpy=True, show_progress_bar=False))


def _semantic_simple_cosine(jd_text: str, resume_content: str) -> int:
    """Single-pair JD vs full resume cosine similarity, 0–100. Used when section breakdown unavailable."""
    if not (jd_text or "").strip() or not (resume_content or "").strip():
        return 0
    try:
        model = _get_sentence_embedding_model()
        emb = _embed_texts(model, [jd_text.strip()[:8000], resume_content.strip()[:12000]])
        if emb is None or emb.shape[0] < 2:
            return 50
        sim = max(0.0, min(1.0, _cosine_sim(emb[0], emb[1])))
        return int(round(100.0 * sim))
    except Exception:
        return 50


def _semantic_match_score(jd_text: str, sections: dict[str, str]) -> int:
    """
    Weighted cosine similarity JD vs summary / recent / older / skills.
    Returns 0-100.
    """
    if not (jd_text or "").strip():
        return 0
    try:
        model = _get_sentence_embedding_model()
    except Exception:
        return 50
    try:
        jd_emb = _embed_texts(model, [jd_text])
        if jd_emb is None:
            return 0
        jd_v = jd_emb[0]

        weights = {
            "summary": 0.30,
            "recent_bullets": 0.40,
            "older_bullets": 0.20,
            "skills": 0.10,
        }
        total_w = 0.0
        acc = 0.0
        for key, w in weights.items():
            text = (sections.get(key) or "").strip()
            if not text:
                continue
            emb = _embed_texts(model, [text])
            if emb is None:
                continue
            sim = max(0.0, min(1.0, _cosine_sim(jd_v, emb[0])))
            acc += w * sim
            total_w += w
        if total_w <= 0:
            return _semantic_simple_cosine(jd_text, " ".join((sections.get(k) or "") for k in sections))
        return int(round(100.0 * acc / total_w))
    except Exception:
        return _semantic_simple_cosine(
            jd_text, " ".join((sections.get(k) or "") for k in ("summary", "recent_bullets", "older_bullets", "skills"))
        )


def _repetition_penalty(jd_keywords: list[str], resume_lower: str) -> int:
    """Penalty 0-15 for stuffing the same JD token many times."""
    if not jd_keywords or not resume_lower:
        return 0
    import re

    penalty = 0
    for kw in jd_keywords[:30]:
        term = kw.replace("_", " ")
        n = len(re.findall(re.escape(term), resume_lower, flags=re.I))
        if n > 8:
            penalty += min(5, n - 8)
    return min(15, penalty)


def _skills_only_penalty(
    matched_keywords: list[str],
    summary_bullets_lower: str,
    skills_lower: str,
) -> int:
    """Penalty when matches appear only in skills, not in summary+bullets."""
    if not matched_keywords:
        return 0
    only_skills = 0
    for kw in matched_keywords:
        st = kw.replace("_", " ")
        in_sb = st in summary_bullets_lower or kw in summary_bullets_lower
        in_sk = st in skills_lower or kw in skills_lower
        if in_sk and not in_sb:
            only_skills += 1
    return min(15, only_skills * 3)


def compute_keyword_match(
    jd_text: str, resume_content: str
) -> tuple[int, list[str], list[str], dict[str, list[str]] | None]:
    """Keyword-only score 0-100 + match lists."""
    jd_keywords = _extract_keywords(jd_text)
    tfidf_kw = _compute_tfidf_keywords([jd_text])
    all_jd_keywords = list(dict.fromkeys(jd_keywords + tfidf_kw))[:50]

    if not all_jd_keywords:
        return 0, [], [], None

    resume_lower = resume_content.lower()
    matched = []
    missing = []
    locations: dict[str, list[str]] = {}

    for kw in all_jd_keywords:
        search_term = kw.replace("_", " ")
        if search_term in resume_lower or kw in resume_lower:
            matched.append(kw)
            locations[kw] = ["resume"]
        else:
            missing.append(kw)

    score = int(100 * len(matched) / len(all_jd_keywords)) if all_jd_keywords else 0
    score = min(100, max(0, score))
    return score, matched, missing, locations if locations else None


def compute_score(jd_text: str, resume_content: str) -> ATSResult:
    """
    Compute ATS keyword match score (0-100).

    Extracts keywords from JD via spaCy + TF-IDF, checks presence in resume content.
    Filters common stop words.

    Args:
        jd_text: Job description text
        resume_content: Concatenated resume content (summary, bullets, competencies)

    Returns:
        ATSResult with score, matched_keywords, missing_keywords
    """
    kw, matched, missing, locs = compute_keyword_match(jd_text, resume_content)
    sem = _semantic_simple_cosine(jd_text, resume_content)
    rep = _repetition_penalty(
        _extract_keywords(jd_text) + _compute_tfidf_keywords([jd_text])[:20],
        resume_content.lower(),
    )
    final = int(round(0.45 * kw + 0.55 * sem))
    final = max(0, min(100, final - rep))

    return ATSResult(
        score=final,
        matched_keywords=matched,
        missing_keywords=missing,
        keyword_locations=locs,
        keyword_score=kw,
        semantic_score=sem,
        final_score=final,
    )


def compute_score_for_version(
    jd_text: str,
    resume_content: str,
    sections: dict[str, str],
) -> ATSResult:
    """
    Full ATS: keyword + semantic (section-weighted) + penalties.
    `resume_content` should be full concatenated text for keyword matching.
    """
    kw, matched, missing, locs = compute_keyword_match(jd_text, resume_content)
    sem = _semantic_match_score(jd_text, sections)
    resume_lower = resume_content.lower()
    summary_bullets = (
        (sections.get("summary") or "")
        + " "
        + (sections.get("recent_bullets") or "")
        + " "
        + (sections.get("older_bullets") or "")
    ).lower()
    skills_lower = (sections.get("skills") or "").lower()
    rep = _repetition_penalty(matched, resume_lower)
    sk = _skills_only_penalty(matched, summary_bullets, skills_lower)
    final = int(round(0.40 * kw + 0.60 * sem))
    final = max(0, min(100, final - rep - sk))

    return ATSResult(
        score=final,
        matched_keywords=matched,
        missing_keywords=missing,
        keyword_locations=locs,
        keyword_score=kw,
        semantic_score=sem,
        final_score=final,
    )
