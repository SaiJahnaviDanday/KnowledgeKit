import json
import re
from pathlib import Path


GRAPH_PATH = Path(__file__).parent.parent / "graph_store.json"

# A small controlled vocabulary keeps the first graph predictable and easy to inspect.
CONCEPTS = {
    "large language model": ("large language models", "llm", "llms"),
    "transformer": ("transformer", "transformers", "attention mechanism"),
    "pretraining": ("pretraining", "pre-training", "pre trained"),
    "fine tuning": ("fine tuning", "fine-tuning", "finetuning"),
    "reinforcement learning": ("reinforcement learning", "rl", "rlhf"),
    "reasoning": ("reasoning", "chain of thought", "problem solving"),
    "retrieval augmented generation": ("retrieval augmented generation", "rag"),
    "parameter efficient fine tuning": ("parameter efficient", "peft", "lora"),
    "hallucination": ("hallucination", "hallucinations"),
    "scaling": ("scaling", "scaling laws", "scale"),
}


def _normalize(text):
    return " ".join(text.lower().split())


def _contains_term(text, term):
    return bool(re.search(rf"\b{re.escape(term)}\b", text))


def _concepts_in_text(text):
    normalized = _normalize(text)
    found = []
    for concept, aliases in CONCEPTS.items():
        if any(_contains_term(normalized, alias) for alias in aliases):
            found.append(concept)
    return found


def build_graph(chunks, metadatas):
    graph = {"nodes": {}, "edges": []}
    edge_keys = set()

    def add_node(node_id, node_type, **properties):
        graph["nodes"][node_id] = {"type": node_type, **properties}

    def add_edge(source, relation, target):
        key = (source, relation, target)
        if key not in edge_keys:
            graph["edges"].append(
                {"source": source, "relation": relation, "target": target}
            )
            edge_keys.add(key)

    for index, (chunk, metadata) in enumerate(zip(chunks, metadatas)):
        source = metadata.get("source", "unknown")
        chunk_index = metadata.get("chunk_index", index)
        document_id = f"document:{source}"
        chunk_id = f"chunk:{source}:{chunk_index}"

        add_node(document_id, "document", source=source)
        add_node(
            chunk_id,
            "chunk",
            source=source,
            chunk_index=chunk_index,
            text=chunk,
        )
        add_edge(chunk_id, "part_of", document_id)

        for concept in _concepts_in_text(chunk):
            concept_id = f"concept:{concept}"
            add_node(concept_id, "concept", name=concept)
            add_edge(chunk_id, "mentions", concept_id)

    GRAPH_PATH.write_text(json.dumps(graph, indent=2), encoding="utf-8")
    return graph


def load_graph():
    if not GRAPH_PATH.exists():
        return {"nodes": {}, "edges": []}
    return json.loads(GRAPH_PATH.read_text(encoding="utf-8"))


def search_graph_context(query, max_chunks=5):
    graph = load_graph()
    normalized_query = _normalize(query)
    query_concepts = [
        concept
        for concept, aliases in CONCEPTS.items()
        if any(_contains_term(normalized_query, alias) for alias in aliases)
    ]

    if not query_concepts:
        return ""

    concept_ids = {f"concept:{concept}" for concept in query_concepts}
    chunk_scores = {}
    for edge in graph["edges"]:
        if edge["relation"] == "mentions" and edge["target"] in concept_ids:
            chunk_scores[edge["source"]] = chunk_scores.get(edge["source"], 0) + 1

    ranked_chunks = sorted(
        chunk_scores.items(), key=lambda item: item[1], reverse=True
    )[:max_chunks]

    context_parts = []
    for chunk_id, score in ranked_chunks:
        node = graph["nodes"].get(chunk_id, {})
        context_parts.append(
            f"[Graph Source: {node.get('source', 'unknown')} | "
            f"Chunk: {node.get('chunk_index', '?')} | "
            f"Matched concepts: {score}]\n{node.get('text', '')}"
        )

    return "\n\n---\n\n".join(context_parts)
