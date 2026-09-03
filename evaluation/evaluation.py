import re


SOURCE_PATTERN = re.compile(
    r"(?:Graph Source|Web Source|Source):\s*([^|\]\n]+)", re.IGNORECASE
)


def _unique(values):
    return list(dict.fromkeys(value for value in values if value))


def _as_set(values):
    return {str(value).strip().lower() for value in values if str(value).strip()}


def _safe_ratio(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else 0.0


def _normalize_for_match(text):
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _contains_phrase(text, phrase):
    normalized_text = _normalize_for_match(text)
    normalized_phrase = _normalize_for_match(phrase)
    return bool(normalized_phrase and normalized_phrase in normalized_text)


def extract_sources(context):
    return _unique(match.strip() for match in SOURCE_PATTERN.findall(context or ""))


def retrieval_metrics(retrieved_sources, expected_sources):
    retrieved = _as_set(retrieved_sources)
    expected = _as_set(expected_sources)
    relevant = retrieved & expected
    precision = _safe_ratio(len(relevant), len(retrieved))
    recall = _safe_ratio(len(relevant), len(expected))
    f1 = _safe_ratio(2 * precision * recall, precision + recall)
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "hit_rate": 1.0 if relevant else 0.0,
        "source_coverage": recall,
    }


def concept_recall(context, expected_concepts):
    normalized_context = (context or "").lower()
    expected = _unique(concept.lower() for concept in expected_concepts)
    found = [concept for concept in expected if concept in normalized_context]
    return {
        "concept_recall": _safe_ratio(len(found), len(expected)),
        "found_concepts": found,
        "missing_concepts": [concept for concept in expected if concept not in found],
    }


def graph_path_accuracy(graph, expected_relationships):
    expected = {
        (
            item["source"].lower(),
            item["relation"].lower(),
            item["target"].lower(),
        )
        for item in expected_relationships
    }
    actual = {
        (
            edge.get("source", "").lower(),
            edge.get("relation", "").lower(),
            edge.get("target", "").lower(),
        )
        for edge in (graph or {}).get("edges", [])
    }
    matched = expected & actual
    return {
        "graph_path_accuracy": _safe_ratio(len(matched), len(expected)),
        "matched_relationships": len(matched),
        "expected_relationships": len(expected),
    }


def agent_metrics(tool_calls, expected_tools, useful_steps, total_steps):
    selected = _as_set(call.get("tool") for call in tool_calls)
    expected = _as_set(expected_tools)
    correct_tools = selected & expected
    return {
        "tool_selection_accuracy": _safe_ratio(len(correct_tools), len(expected)),
        "step_efficiency": _safe_ratio(useful_steps, total_steps),
        "planning_success": _safe_ratio(len(correct_tools), len(expected)),
        "selected_tools": sorted(selected),
    }


def answer_metrics(answer, expected_topics, expected_claims, context):
    topics = _unique(expected_topics)
    answered_topics = [
        topic for topic in topics if _contains_phrase(answer, topic)
    ]

    supported_claims = 0
    cited_claims = 0
    context_sources = {source.lower() for source in extract_sources(context)}
    for claim in expected_claims:
        claim_text = claim.get("text", "")
        claim_source = claim.get("source", "").lower()
        claim_supported = (
            _contains_phrase(answer, claim_text)
            and _contains_phrase(context, claim_text)
        )
        if claim_supported:
            supported_claims += 1
        if (
            claim_source
            and claim_source in context_sources
            and _contains_phrase(answer, claim.get("source", ""))
        ):
            cited_claims += 1

    return {
        "answer_relevance": _safe_ratio(len(answered_topics), len(topics)),
        "completeness": _safe_ratio(len(answered_topics), len(topics)),
        "faithfulness": _safe_ratio(supported_claims, len(expected_claims)),
        "citation_correctness": _safe_ratio(cited_claims, len(expected_claims)),
        "citation_coverage": _safe_ratio(cited_claims, len(expected_claims)),
        "answered_topics": answered_topics,
    }


def latency_metrics(result):
    timings = result.get("latencies_ms", {})
    return {
        "planning_ms": timings.get("planning_ms", 0.0),
        "graph_retrieval_ms": timings.get("graph_retrieval_ms", 0.0),
        "semantic_retrieval_ms": timings.get("semantic_retrieval_ms", 0.0),
        "keyword_retrieval_ms": timings.get("keyword_retrieval_ms", 0.0),
        "web_search_ms": timings.get("web_search_ms", 0.0),
        "retrieval_ms": timings.get("retrieval_ms", 0.0),
        "ttft_ms": result.get("ttft_ms"),
        "total_ms": result.get("total_ms"),
    }


def evaluate_case(case, result):
    context = result.get("context", "")
    sources = extract_sources(context)
    report = {
        "id": case.get("id"),
        "retrieval_type": case.get("retrieval_type", "unspecified"),
        "question": case.get("question"),
        "retrieval": retrieval_metrics(sources, case.get("expected_sources", [])),
        "concepts": concept_recall(context, case.get("expected_concepts", [])),
        "agent": agent_metrics(
            result.get("tool_calls", []),
            case.get("expected_tools", []),
            result.get("useful_steps", 0),
            result.get("steps", 0),
        ),
        "answer": answer_metrics(
            result.get("answer", ""),
            case.get("expected_topics", []),
            case.get("expected_claims", []),
            context,
        ),
        "latency": latency_metrics(result),
    }
    return report
