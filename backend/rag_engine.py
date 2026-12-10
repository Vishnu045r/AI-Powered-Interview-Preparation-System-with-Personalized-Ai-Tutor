"""
Lightweight RAG (Retrieval-Augmented Generation) layer for learning-resource
recommendations, used by both roadmap generators in this app:
  - ai_engine.build_roadmap            (post-interview "what to learn next")
  - resume_parser.analyze_career_path  (career-path skill-gap roadmap)

Retrieval uses classic TF-IDF + cosine similarity over a small curated
knowledge base built from the same resource names already used elsewhere in
this app (question_bank.LEARNING_RESOURCES) -- implemented from scratch in
pure Python (no scikit-learn / numpy / network calls / API keys required), so
it always works, is free, and is fully deterministic.

This is the "R" in RAG: given a free-text query (a weak topic name, a missing
skill name, anything), `retrieve_resources()` returns the resources whose text
is *measurably* most relevant, instead of a fixed keyword-to-bucket lookup
table. The "AG" part happens in the caller: the retrieved resources are either
shown directly (no LLM configured) or handed to the LLM as grounding context
so it writes about real, retrieved resources instead of inventing course/book
names from parametric memory.
"""
import re
import math
from collections import Counter
from typing import List, Dict, Any

from question_bank import LEARNING_RESOURCES

# Rich tag text per existing resource bucket -- gives the retrieval index a
# meaningful vocabulary to match free-text queries against, since a bare
# bucket name like "dsa" or "hr" has almost no text to match on by itself.
_BUCKET_TAGS: Dict[str, str] = {
    "programming": "programming coding style clean code syntax software engineering fundamentals object oriented programming oop classes objects inheritance polymorphism encapsulation abstraction",
    "dsa": "data structures algorithms arrays linked lists trees graphs sorting recursion "
           "dynamic programming big-o time complexity space complexity leetcode coding problems",
    "frontend": "frontend react css html javascript typescript user interface web components next.js",
    "backend": "backend rest api server node.js django flask fastapi spring boot microservices",
    "database": "database sql query schema indexing postgres mysql mongodb dbms normalization "
                "joins transactions",
    "system_design": "system design architecture scalability microservices load balancing "
                      "distributed systems high level design low level design caching",
    "ai_ml": "machine learning deep learning neural networks nlp computer vision pytorch "
             "tensorflow llm large language models artificial intelligence",
    "data": "data analysis visualization pandas numpy statistics tableau power bi excel",
    "cloud": "cloud aws azure gcp google cloud deployment infrastructure",
    "devops": "devops ci cd docker kubernetes pipeline jenkins terraform monitoring prometheus grafana",
    "security": "security vulnerability authentication encryption cybersecurity owasp",
    "hr": "behavioral star method leadership teamwork conflict resolution collaboration "
          "communication career goals role fit interview soft skills",
    "general": "general interview practice mock interviews peer practice",
}


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9\+\#]+", text.lower())


class _TfidfIndex:
    """Minimal from-scratch TF-IDF index with cosine-similarity search."""

    def __init__(self, docs: List[Dict[str, Any]]):
        self.docs = docs
        self._doc_tokens = [_tokenize(d["text"]) for d in docs]
        self._doc_freq = Counter()
        for tokens in self._doc_tokens:
            for term in set(tokens):
                self._doc_freq[term] += 1
        self._n_docs = max(len(docs), 1)
        self._doc_vectors = [self._vectorize(tokens) for tokens in self._doc_tokens]

    def _idf(self, term: str) -> float:
        # Smoothed IDF: terms in every doc still get a small positive weight;
        # unseen query terms get a high (but finite) weight, standard TF-IDF behavior.
        return math.log((self._n_docs + 1) / (self._doc_freq.get(term, 0) + 1)) + 1.0

    def _vectorize(self, tokens: List[str]) -> Dict[str, float]:
        if not tokens:
            return {}
        tf = Counter(tokens)
        # Sublinear TF scaling (1 + log(count)) instead of raw counts: a term
        # repeated 3x in a short tag string shouldn't get 3x the weight of a
        # term that appears once in a longer, more topically-correct document --
        # that bias is exactly what let "Data Structures" queries get pulled
        # toward the "data"(-analysis) bucket instead of "dsa" during testing.
        return {term: (1.0 + math.log(count)) * self._idf(term) for term, count in tf.items()}

    @staticmethod
    def _cosine(v1: Dict[str, float], v2: Dict[str, float]) -> float:
        common = set(v1) & set(v2)
        if not common:
            return 0.0
        dot = sum(v1[t] * v2[t] for t in common)
        norm1 = math.sqrt(sum(x * x for x in v1.values()))
        norm2 = math.sqrt(sum(x * x for x in v2.values()))
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot / (norm1 * norm2)

    def query(self, text: str, top_k: int = 3, min_score: float = 0.05) -> List[Dict[str, Any]]:
        q_tokens = _tokenize(text)
        if not q_tokens:
            return []
        q_vec = self._vectorize(q_tokens)
        scored = [
            (doc, self._cosine(q_vec, doc_vec))
            for doc, doc_vec in zip(self.docs, self._doc_vectors)
        ]
        scored.sort(key=lambda pair: pair[1], reverse=True)

        results, seen_titles = [], set()
        for doc, score in scored:
            if score < min_score:
                break
            if doc["title"] in seen_titles:
                continue
            results.append({"title": doc["title"], "bucket": doc["bucket"], "score": round(score, 3)})
            seen_titles.add(doc["title"])
            if len(results) >= top_k:
                break
        return results


def _build_knowledge_base() -> List[Dict[str, Any]]:
    docs = []
    for bucket, resource_names in LEARNING_RESOURCES.items():
        tag_text = _BUCKET_TAGS.get(bucket, bucket)
        for name in resource_names:
            docs.append({"bucket": bucket, "title": name, "text": f"{bucket} {tag_text} {name}"})
    return docs


_KNOWLEDGE_BASE = _build_knowledge_base()
_INDEX = _TfidfIndex(_KNOWLEDGE_BASE)


# Interview-label words that describe the KIND of question, not the subject being learned. Left in the
# query they cause false matches -- e.g. the idiom "Deep-Dive" matched the "Deep Learning" resources for the
# topic "Project Deep-Dive & Architecture", which should map to system-design material instead.
_LABEL_PHRASES = re.compile(r"deep[\s-]*dive|follow[\s-]*up|role[\s-]*play", re.IGNORECASE)
_LABEL_WORDS = {
    "project", "projects", "technical", "application", "applications", "round", "interview", "question",
    "questions", "general", "overview", "introduction", "intro", "and", "of", "the", "in", "for", "a", "to", "your", "on",
}


# Expand common technical abbreviations so short queries can match the
# descriptive vocabulary used in the learning-resource knowledge base.
_QUERY_EXPANSIONS = {
    "dsa": "data structures algorithms",
    "oop": "object oriented programming classes objects inheritance polymorphism encapsulation abstraction",
    "dbms": "database sql",
    "ml": "machine learning",
    "dl": "deep learning",
    "nlp": "natural language processing",
    "cv": "computer vision",
    "genai": "generative artificial intelligence large language models",
    "api": "backend rest api server",
    "ui": "frontend user interface web",
    "ai": "artificial intelligence machine learning",
}


def _clean_query(query: str) -> str:
    """Removes interview labels and expands common technical abbreviations."""
    cleaned = _LABEL_PHRASES.sub(" ", query or "")
    kept = [t for t in _tokenize(cleaned) if t not in _LABEL_WORDS]

    if not kept:
        return query or ""

    expanded = []
    for token in kept:
        expanded.append(token)
        if token in _QUERY_EXPANSIONS:
            expanded.extend(_tokenize(_QUERY_EXPANSIONS[token]))

    return " ".join(expanded)


def retrieve_resources(query: str, top_k: int = 3, min_score: float = 0.05) -> List[str]:
    """Retrieves the top_k most relevant learning-resource titles for a
    free-text query (a weak topic name, a missing skill name, etc.) via TF-IDF
    cosine similarity over the curated knowledge base. Returns [] if nothing
    clears `min_score` -- callers should have their own fallback for that case."""
    hits = _INDEX.query(_clean_query(query), top_k=top_k, min_score=min_score)
    return [h["title"] for h in hits]


def retrieve_resources_detailed(query: str, top_k: int = 3, min_score: float = 0.05) -> List[Dict[str, Any]]:
    """Same as retrieve_resources but keeps the bucket + relevance score, for
    callers that want to log/inspect what was retrieved and why."""
    return _INDEX.query(_clean_query(query), top_k=top_k, min_score=min_score)