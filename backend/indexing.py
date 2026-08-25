from Chunking import chunk_text
from Embedding import create_embedding
from Chromadb import store_chunks


def indexing():
    text_chunks = chunk_text(
        "Books.txt",
        chunk_size=1000,
        chunk_overlap=200
    )

    print(f"Number of chunks: {len(text_chunks)}")

    embeddings = []  # Just the vectors

    for index, chunk in enumerate(text_chunks):
        embedding = create_embedding(chunk)

        # Add ONLY the embedding vector
        embeddings.append(embedding)

        print(f"Embedded chunk {index + 1}/{len(text_chunks)}")

    # Send text chunks + list of vectors to ChromaDB
    store_chunks(text_chunks, embeddings)


indexing()