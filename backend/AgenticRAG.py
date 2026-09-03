import re
import time

from GraphRAG import search_graph_context
from Retrieval import search_context, search_web_context


def _run_tool(tool_name, action, tool_calls, latencies_ms):
    started_at = time.perf_counter()
    context = action()
    elapsed_ms = (time.perf_counter() - started_at) * 1000
    latencies_ms[tool_name] = latencies_ms.get(tool_name, 0.0) + elapsed_ms
    sources = re.findall(
        r"(?:Graph Source|Web Source|Source):\s*([^|\]\n]+)",
        context or "",
        flags=re.IGNORECASE,
    )
    tool_calls.append(
        {
            "tool": tool_name,
            "duration_ms": round(elapsed_ms, 2),
            "sources": sorted(set(source.strip() for source in sources)),
            "has_context": bool(context),
        }
    )
    return context


def _normalized(text):
    return " ".join(text.lower().split())


def _verification_requested(query):
    normalized = _normalized(query)
    return any(
        signal in normalized
        for signal in (
            "verify",
            "verification",
            "check the web",
            "from the web",
            "use research papers and verify",
        )
    )


def _book_requested(query):
    return bool(re.search(r"\bbooks?\b", _normalized(query)))


def _graph_requested(query):
    normalized = _normalized(query)
    return any(
        signal in normalized
        for signal in (
            "compare",
            "how did",
            "influenced",
            "improved",
            "evolved",
            "relationship",
            "connected",
        )
    )


def _requested_topics(query):
    normalized = _normalized(query)
    topic_aliases = {
        "LoRA": ("lora", "low-rank adaptation"),
        "RLHF": ("rlhf", "reinforcement learning from human feedback"),
        "DeepSeek-R1": ("deepseek-r1", "deepseek r1"),
        "Transformer": ("transformer", "transformers"),
    }
    return [
        topic
        for topic, aliases in topic_aliases.items()
        if any(alias in normalized for alias in aliases)
    ]


def _missing_topics(query, context):
    normalized_query = _normalized(query)
    normalized_context = _normalized(context)
    candidates = re.findall(
        r"\b(?:lora|rlhf|deepseek[- ]?r1|transformer|reasoning|llm)s?\b",
        normalized_query,
    )
    return sorted({topic for topic in candidates if topic not in normalized_context})


def run_agentic_retrieval(query, max_steps=3):
    """Plan, execute, and evaluate bounded retrieval actions for one query."""
    trace = []
    contexts = []
    tool_calls = []
    latencies_ms = {}
    retrieval_started_at = time.perf_counter()

    trace.append("Agent step 1: retrieve local evidence.")
    if _graph_requested(query):
        graph_context = _run_tool(
            "search_graph_context",
            lambda: search_graph_context(query, max_chunks=5),
            tool_calls,
            latencies_ms,
        )
        if graph_context:
            contexts.append(graph_context)
            trace.append("Graph retrieval returned concept-linked chunks.")

    topics = _requested_topics(query)
    if topics:
        for topic in topics:
            topic_context = _run_tool(
                "search_context",
                lambda topic=topic: search_context(
                    topic,
                    n_results=5,
                    max_distance=1.2,
                    max_chunks=2,
                    keyword_first=True,
                ),
                tool_calls,
                latencies_ms,
            )
            if topic_context:
                contexts.append(topic_context)
                trace.append(f"Targeted retrieval returned evidence for {topic}.")
    else:
        semantic_context = _run_tool(
            "search_context",
            lambda: search_context(
                query,
                n_results=8,
                max_distance=1.2,
                max_chunks=4,
                keyword_first=False,
            ),
            tool_calls,
            latencies_ms,
        )
        if semantic_context:
            contexts.append(semantic_context)
            trace.append("Semantic retrieval returned supporting passages.")

    if _book_requested(query):
        books_context = _run_tool(
            "search_context",
            lambda: search_context(
                f"books related to {query}",
                n_results=8,
                max_distance=1.2,
                max_chunks=3,
                source_filter="Books.txt",
                keyword_first=False,
            ),
            tool_calls,
            latencies_ms,
        )
        if books_context:
            contexts.append(books_context)
            trace.append("Book retrieval returned Books.txt recommendations.")

    local_context = "\n\n---\n\n".join(contexts)
    missing_topics = _missing_topics(query, local_context)
    verification_requested = _verification_requested(query)
    web_attempted = False
    web_succeeded = False
    trace.append(
        "Agent evaluation: "
        f"missing topics={missing_topics or 'none'}, "
        f"verification requested={verification_requested}."
    )

    if max_steps >= 2 and (verification_requested or not local_context):
        trace.append("Agent step 2: local evidence is not sufficient for the requested verification; search the web.")
        web_attempted = True
        web_context = _run_tool(
            "search_web_context",
            lambda: search_web_context(query, max_results=3),
            tool_calls,
            latencies_ms,
        )
        if web_context:
            contexts.append(web_context)
            web_succeeded = True
            trace.append("Web retrieval returned external verification context.")
        else:
            trace.append("Web retrieval returned no usable context.")

    if max_steps >= 3:
        trace.append("Agent step 3: combine evidence and stop.")

    return {
        "context": "\n\n---\n\n".join(contexts),
        "trace": trace,
        "steps": min(max_steps, 2 + int(web_attempted)),
        "useful_steps": int(bool(local_context)) + int(web_succeeded) + 1,
        "tool_calls": tool_calls,
        "latencies_ms": {
            **latencies_ms,
            "retrieval_ms": (time.perf_counter() - retrieval_started_at) * 1000,
        },
        "requested_topics": topics,
        "missing_topics": missing_topics,
    }
