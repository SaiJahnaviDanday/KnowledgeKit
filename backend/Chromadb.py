import chromadb
import uuid


client = chromadb.PersistentClient(path="./chroma_db")

collection = client.get_or_create_collection(
    name="knowledgekit",
    metadata={
        "description": "KnowledgeKit document collection"
    }
)


def store_chunks(chunks, embeddings, metadatas):
    number_of_chunks = collection.count()

    print(f"Your collection has {number_of_chunks} chunks.")
    ids = [
        str(uuid.uuid4())
        for _ in chunks
    ]

    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    print(f"Stored {len(chunks)} chunks successfully!")
