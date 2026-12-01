import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.deployment import Deployment
from app.models.incident import Incident
from app.schemas.ai import RagCitation, RagQueryResponse

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "can",
        "do",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "me",
        "of",
        "on",
        "or",
        "the",
        "to",
        "what",
        "when",
        "which",
        "with",
    }
)


@dataclass(frozen=True)
class _KnowledgeDoc:
    source_id: str
    source_type: Literal["deployment", "incident", "runbook"]
    title: str
    content: str


RUNBOOK_DOCS: tuple[_KnowledgeDoc, ...] = (
    _KnowledgeDoc(
        source_id="runbook-prod-hitl",
        source_type="runbook",
        title="Production Release & HITL Policy",
        content=(
            "Production deployments and high-risk changes with risk_score >= 70 require "
            "explicit human-in-the-loop approver sign-off before execution. Rollbacks clone "
            "the last known succeeded version as a new pending request."
        ),
    ),
    _KnowledgeDoc(
        source_id="runbook-sev1-triage",
        source_type="runbook",
        title="SEV1 Incident & Rollback Runbook",
        content=(
            "For SEV1 or SEV2 outages following a release, acknowledge the open incident, "
            "inspect Prometheus metrics and error budget burn, and trigger rollback to the "
            "prior healthy commit SHA."
        ),
    ),
    _KnowledgeDoc(
        source_id="runbook-k8s-hpa",
        source_type="runbook",
        title="Kubernetes Rollout & Readiness Runbook",
        content=(
            "DeployGuard runs stateless replicas behind Kubernetes HPA, PodDisruptionBudget, "
            "and NetworkPolicy. Readiness probes verify PostgreSQL connectivity while liveness "
            "checks process health."
        ),
    ),
)


def tokenize(text: str) -> list[str]:
    raw = re.findall(r"[a-z0-9_]+", text.lower())
    tokens: list[str] = []
    for word in raw:
        if word in _STOPWORDS or len(word) < 2:
            continue
        tokens.append(word[:-1] if word.endswith("s") and len(word) > 4 else word)
    return tokens


def _score_docs(
    query_tokens: list[str], docs: list[_KnowledgeDoc]
) -> list[tuple[int, float, list[str]]]:
    if not query_tokens or not docs:
        return []
    doc_tokens_list = [tokenize(f"{doc.title} {doc.content}") for doc in docs]
    total_docs = len(doc_tokens_list)
    df: Counter[str] = Counter()
    for tokens in doc_tokens_list:
        df.update(set(tokens))

    def idf(term: str) -> float:
        return math.log((total_docs + 1) / (df.get(term, 0) + 1)) + 1.0

    q_tf = Counter(query_tokens)
    q_vec = {term: (count / len(query_tokens)) * idf(term) for term, count in q_tf.items()}
    q_norm = math.sqrt(sum(val * val for val in q_vec.values()))
    if q_norm == 0.0:
        return []

    scored: list[tuple[int, float, list[str]]] = []
    for idx, d_tokens in enumerate(doc_tokens_list):
        if not d_tokens:
            continue
        d_tf = Counter(d_tokens)
        d_vec = {term: (count / len(d_tokens)) * idf(term) for term, count in d_tf.items()}
        d_norm = math.sqrt(sum(val * val for val in d_vec.values()))
        if d_norm == 0.0:
            continue
        dot = sum(q_vec[term] * d_vec[term] for term in q_vec if term in d_vec)
        cosine = dot / (q_norm * d_norm)
        matched = sorted(set(q_vec).intersection(d_vec))
        bonus = 0.05 * len(matched) if matched else 0.0
        scored.append((idx, round(min(1.0, cosine + bonus), 4), matched))
    return scored


def query_sre_runbooks(
    db: Session,
    *,
    query: str,
    service_name: str | None = None,
    limit: int = 3,
) -> RagQueryResponse:
    settings = get_settings()
    docs: list[_KnowledgeDoc] = list(RUNBOOK_DOCS)

    dep_stmt = select(Deployment).order_by(Deployment.created_at.desc()).limit(25)
    inc_stmt = select(Incident).order_by(Incident.created_at.desc()).limit(25)
    if service_name:
        dep_stmt = dep_stmt.where(Deployment.service_name == service_name)
        inc_stmt = inc_stmt.where(Incident.service_name == service_name)

    for dep in db.scalars(dep_stmt):
        docs.append(
            _KnowledgeDoc(
                source_id=dep.id,
                source_type="deployment",
                title=f"{dep.service_name} {dep.version} ({dep.environment.value})",
                content=(
                    f"Deployment status={dep.status.value}, risk_score={dep.risk_score}, "
                    f"commit={dep.commit_sha}, change={dep.change_summary}."
                ),
            )
        )
    for inc in db.scalars(inc_stmt):
        docs.append(
            _KnowledgeDoc(
                source_id=inc.id,
                source_type="incident",
                title=f"{inc.severity.value.upper()} {inc.service_name}: {inc.title}",
                content=f"Incident status={inc.status.value}. {inc.description}",
            )
        )

    ranked = _score_docs(tokenize(query), docs)
    ranked.sort(key=lambda item: item[1], reverse=True)

    citations: list[RagCitation] = []
    for idx, score, matched in ranked:
        if score < settings.rag_min_similarity or not matched:
            continue
        doc = docs[idx]
        citations.append(
            RagCitation(
                source_id=doc.source_id,
                source_type=doc.source_type,
                title=doc.title,
                snippet=doc.content,
                similarity_score=score,
                matched_terms=matched,
            )
        )
        if len(citations) >= limit:
            break

    if not citations:
        answer = (
            f"No grounded runbooks, deployments, or incidents matched '{query}' "
            "above the similarity threshold."
        )
    else:
        answer = " | ".join(f"[{c.title}] {c.snippet}" for c in citations)

    return RagQueryResponse(query=query, grounded=True, answer=answer, citations=citations)
