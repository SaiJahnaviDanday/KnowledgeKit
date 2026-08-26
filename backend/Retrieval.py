from Embedding import create_embedding
from Chromadb import collection


def search_context(query, n_results=3):

    query_embedding = create_embedding(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"]
    )

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    context_parts = []

    for document, metadata in zip(documents, metadatas):
        source = metadata["source"]

        context_parts.append(
            f"[Source: {source}]\n{document}"
        )

    return "\n\n---\n\n".join(context_parts)