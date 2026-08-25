import chromadb

client = chromadb.PersistentClient(path="./chroma_db")

collection = client.get_or_create_collection(
    name="knowledgekit",
    metadata={"description": "A collection of book chunks for KnowledgeKit."}
)


def store_chunks(chunks, embeddings):

    collection.add(
        ids=[f"chunk_{i}" for i in range(len(chunks))],
        documents=chunks,
        embeddings=embeddings,
        metadatas=[
            {"chunk_index": i}
            for i in range(len(chunks))
        ]
    )

    print(f"Stored {len(chunks)} chunks successfully!")

    # Verify what was actually stored
    data = collection.get(
        limit=2,
        include=["documents", "metadatas"]
    )

    print("\nVerification:")
    for i, document in enumerate(data["documents"]):
        print(f"\n--- Chunk {i + 1} ---")
        print(document[:300])