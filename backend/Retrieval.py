from Embedding import create_embedding
from Chromadb import collection

def search_context(query, top_k=5):
    # Create an embedding for the query
    query_embedding = create_embedding(query)

    # Perform a similarity search in the ChromaDB collection
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    # Get the documents from the first query
    documents = results["documents"][0]

    # Combine chunks into one context
    context = "\n\n---\n\n".join(documents)

    return context

# query = "What is this book about the Evaluation and guidelined from childhood?"

# results = retrieve_relevant_chunks(query, top_k=6)
# print(f"Top {len(results['documents'][0])} relevant chunks for the query: '{query}'")

# for i, document in enumerate(results["documents"][0]):
#     print(f"\n--- Result {i + 1} ---")
#     print(document)
#     print("Distance:", results["distances"][0][i])