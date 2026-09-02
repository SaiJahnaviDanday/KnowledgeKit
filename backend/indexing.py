from pathlib import Path

from Chunking import chunk_text, extract_pdf_to_text, chunk_books_text
from Embedding import create_embedding
from Chromadb import store_chunks
from GraphRAG import build_graph


DOCUMENTS_DIR = Path(__file__).parent.parent / "documents"


def read_document(file_path):
    """Read a PDF or TXT document and return its text."""

    if file_path.suffix.lower() == ".pdf":
        return extract_pdf_to_text(file_path)

    elif file_path.suffix.lower() == ".txt":
        return file_path.read_text(encoding="utf-8")

    return None


def indexing():
    all_chunks = []
    all_embeddings = []
    all_metadata = []

    # Loop through every file in the documents folder
    for file_path in DOCUMENTS_DIR.iterdir():

        # Skip folders
        if not file_path.is_file():
            continue

        print(f"\nProcessing: {file_path.name}")

        text = read_document(file_path)

        if not text or not text.strip():
            print(f"Skipping {file_path.name}: No readable text found")
            continue

        if file_path.name.lower() == "books.txt":
            chunks = chunk_books_text(text)
            chunk_mode = "structured_book_record"
        else:
            chunks = chunk_text(
                text,
                chunk_size=1000,
                chunk_overlap=200
            )
            chunk_mode = "fixed_size_text"

        print(f"Created {len(chunks)} chunks")

        # Embed each chunk
        for index, chunk in enumerate(chunks):
            embedding = create_embedding(chunk)

            all_chunks.append(chunk)
            all_embeddings.append(embedding)

            # Remember which document this chunk came from
            metadata = {
                "source": file_path.name,
                "chunk_index": index,
                "chunk_mode": chunk_mode,
            }

            if file_path.name.lower() == "books.txt":
                lines = [line.strip() for line in chunk.splitlines() if line.strip()]
                for line in lines:
                    lowered = line.lower()
                    if lowered.startswith("title:"):
                        metadata["title"] = line.split(":", 1)[1].strip()
                    elif lowered.startswith("author:"):
                        metadata["author"] = line.split(":", 1)[1].strip()
                    elif lowered.startswith("year:"):
                        metadata["year"] = line.split(":", 1)[1].strip()

            all_metadata.append(metadata)

            print(
                f"Embedded {file_path.name} "
                f"chunk {index + 1}/{len(chunks)}"
            )

    # Store everything together
    if all_chunks:
        build_graph(all_chunks, all_metadata)
        print("Built graph_store.json from indexed chunks.")

        store_chunks(
            all_chunks,
            all_embeddings,
            all_metadata
        )

        print(f"\n✅ Successfully stored {len(all_chunks)} chunks!")

    else:
        print("No documents found to index.")


if __name__ == "__main__":
    indexing()
