from Embedding import create_embedding
from Chromadb import collection
import re


def _normalize_text(text):
    return " ".join(text.split()).strip().lower()


def _is_relevant(distance, max_distance):
    return distance is not None and distance <= max_distance


def _tokenize_query(query):
    return re.findall(r"[A-Za-z0-9]+", query.lower())


def _chunk_matches_keywords(chunk_text, keywords):
    if not keywords:
        return False

    normalized_chunk = chunk_text.lower()
    return all(re.search(rf"\\b{re.escape(keyword)}\\b", normalized_chunk) for keyword in keywords)


def search_keyword_context(query, max_chunks=3):
    keywords = _tokenize_query(query)
    if not keywords:
        return ""

    results = collection.get(include=["documents", "metadatas"])
    documents = results.get("documents", [])
    metadatas = results.get("metadatas", [])

    matched_chunks = []
    seen_chunks = set()

    for document, metadata in zip(documents, metadatas):
        if not _chunk_matches_keywords(document, keywords):
            continue

        normalized_document = _normalize_text(document)
        if normalized_document in seen_chunks:
            continue

        seen_chunks.add(normalized_document)
        matched_chunks.append(
            {
                "source": metadata.get("source", "unknown"),
                "chunk_index": metadata.get("chunk_index", "?"),
                "document": document,
            }
        )

        if len(matched_chunks) >= max_chunks:
            break

    context_parts = []
    for item in matched_chunks:
        context_parts.append(
            f"[Source: {item['source']} | Chunk: {item['chunk_index']} | Keyword Match]\n"
            f"{item['document']}"
        )

    return "\n\n---\n\n".join(context_parts)


def search_context(query, n_results=5, max_distance=1.2, max_chunks=3):
    keyword_context = search_keyword_context(query, max_chunks=max_chunks)
    if keyword_context:
        return keyword_context

    query_embedding = create_embedding(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"]
    )

    documents = results["documents"][0] if results.get("documents") else []
    metadatas = results["metadatas"][0] if results.get("metadatas") else []
    distances = results["distances"][0] if results.get("distances") else []

    ranked_chunks = []
    seen_chunks = set()

    for document, metadata, distance in zip(documents, metadatas, distances):
        if not _is_relevant(distance, max_distance):
            continue

        normalized_document = _normalize_text(document)
        if normalized_document in seen_chunks:
            continue

        seen_chunks.add(normalized_document)
        source = metadata["source"]
        chunk_index = metadata.get("chunk_index", "?")
        ranked_chunks.append(
            {
                "distance": distance,
                "source": source,
                "chunk_index": chunk_index,
                "document": document,
            }
        )

    ranked_chunks.sort(key=lambda item: item["distance"])
    ranked_chunks = ranked_chunks[:max_chunks]

    context_parts = []
    for item in ranked_chunks:
        context_parts.append(
            f"[Source: {item['source']} | Chunk: {item['chunk_index']} | Distance: {item['distance']:.4f}]\n"
            f"{item['document']}"
        )

    return "\n\n---\n\n".join(context_parts)
