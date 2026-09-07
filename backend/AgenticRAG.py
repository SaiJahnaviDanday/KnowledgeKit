"""Bounded autonomous retrieval agent."""

import json
import os
import re
import time

from dotenv import load_dotenv
from openai import AsyncOpenAI

from GraphRAG import search_graph_context
from Retrieval import search_context, search_web_context

load_dotenv()
_model = os.getenv("Global_API_MODEL")
_client = AsyncOpenAI(base_url=os.getenv("Global_API_URL"), api_key=os.getenv("Global_API_KEY"))
_TOOL_NAMES = {"search_local", "search_books", "search_graph", "search_web", "finish"}


def _extract_sources(context):
    return sorted(set(source.strip() for source in re.findall(
        r"(?:Graph Source|Web Source|Source):\s*([^|\]\n]+)", context or "", flags=re.IGNORECASE
    )))


def _parse_json(content):
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", (content or "").strip(), flags=re.IGNORECASE)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if not match:
            return {}
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}
    return value if isinstance(value, dict) else {}


def _fallback_action(query, attempted_tools):
    normalized = query.lower()
    if any(signal in normalized for signal in ("search the web", "search online", "latest", "news", "browse")):
        preferred = "search_web"
    elif "book" in normalized:
        preferred = "search_books"
    elif any(signal in normalized for signal in ("compare", "relationship", "influenced", "evolved", "how did")):
        preferred = "search_graph"
    else:
        preferred = "search_local"
    if preferred not in attempted_tools:
        return {"tool": preferred, "query": query, "reason": "Fallback retrieval action."}
    if "search_local" not in attempted_tools:
        return {"tool": "search_local", "query": query, "reason": "Fallback evidence check."}
    return {"tool": "finish", "query": query, "reason": "No new retrieval tool is available."}


async def _plan_next_action(query, evidence, attempted_tools, trace):
    state = {
        "user_query": query,
        "tools_already_used": attempted_tools,
        "evidence_sources": sorted(set(source for item in evidence for source in item["sources"])),
        "evidence_summary": "\n\n".join(item["context"][:1800] for item in evidence),
    }
    planner_messages = [
        {"role": "system", "content": (
            "You are the planning component of a retrieval agent. Choose exactly one next action. "
            "Use only the listed tools. Do not answer the user. Prefer local evidence first, use graph "
            "for relationships, books for book recommendations, and web only when explicitly requested "
            "or when current/external verification is requested. Stop when evidence is sufficient. "
            "Return JSON only: {\"tool\": \"search_local|search_books|search_graph|search_web|finish\", "
            "\"query\": \"focused query\", \"reason\": \"short reason\"}."
        )},
        {"role": "user", "content": json.dumps(state)},
    ]
    try:
        response = await _client.chat.completions.create(model=_model, messages=planner_messages, temperature=0)
        action = _parse_json(response.choices[0].message.content)
    except Exception as exc:
        trace.append(f"Planner unavailable; using guarded fallback ({type(exc).__name__}).")
        action = {}
    if action.get("tool") not in _TOOL_NAMES:
        action = _fallback_action(query, attempted_tools)
    action["query"] = str(action.get("query") or query).strip()[:500]
    action["reason"] = str(action.get("reason") or "Planner-selected retrieval action.").strip()[:300]
    return action


def _execute_tool(action):
    tool, query = action["tool"], action["query"]
    if tool == "search_local":
        return search_context(query, n_results=8, max_distance=1.2, max_chunks=4, keyword_first=True)
    if tool == "search_books":
        return search_context(query, n_results=8, max_distance=1.2, max_chunks=4, source_filter="Books.txt", keyword_first=True)
    if tool == "search_graph":
        return search_graph_context(query, max_chunks=5)
    if tool == "search_web":
        return search_web_context(query, max_results=3)
    return ""


async def run_autonomous_retrieval(query, max_steps=4):
    """Plan, execute, observe, and stop after bounded retrieval actions."""
    started_at = time.perf_counter()
    trace = ["Autonomous agent started: planner is selecting retrieval tools."]
    evidence, tool_calls, attempted_tools = [], [], []
    stop_reason = "maximum steps reached"

    for step in range(1, max_steps + 1):
        action = await _plan_next_action(query, evidence, attempted_tools, trace)
        tool = action["tool"]
        trace.append(f"Agent step {step}: planned {tool} ({action['reason']})")
        if tool == "finish":
            stop_reason = action["reason"]
            trace.append("Agent stopped: planner judged the available evidence sufficient.")
            break
        if tool in attempted_tools:
            stop_reason = "duplicate tool prevented"
            trace.append(f"Agent stopped: {tool} was already attempted.")
            break
        attempted_tools.append(tool)
        tool_started_at = time.perf_counter()
        try:
            context = _execute_tool(action)
            error = None
        except Exception as exc:
            context, error = "", f"{type(exc).__name__}: {exc}"
        duration_ms = (time.perf_counter() - tool_started_at) * 1000
        sources = _extract_sources(context)
        call = {"tool": tool, "query": action["query"], "duration_ms": round(duration_ms, 2), "sources": sources, "has_context": bool(context)}
        if error:
            call["error"] = error
            trace.append(f"{tool} failed; the agent will reassess with remaining tools.")
        elif context:
            evidence.append({"tool": tool, "context": context, "sources": sources})
            trace.append(f"{tool} returned evidence from {', '.join(sources) or 'the index'}.")
        else:
            trace.append(f"{tool} returned no usable evidence.")
        tool_calls.append(call)

    if not evidence:
        stop_reason = "no usable evidence found"
    trace.append(f"Agent finished after {len(tool_calls)} tool call(s): {stop_reason}.")
    return {
        "context": "\n\n---\n\n".join(item["context"] for item in evidence),
        "trace": trace,
        "steps": len(tool_calls),
        "useful_steps": sum(bool(item["context"]) for item in evidence),
        "tool_calls": tool_calls,
        "latencies_ms": {"retrieval_ms": round((time.perf_counter() - started_at) * 1000, 2), "tool_ms": round(sum(item["duration_ms"] for item in tool_calls), 2)},
        "stop_reason": stop_reason,
        "planner_type": "llm",
    }


async def run_agentic_retrieval(query, max_steps=4):
    """Compatibility alias for callers using the old function name."""
    return await run_autonomous_retrieval(query, max_steps=max_steps)
