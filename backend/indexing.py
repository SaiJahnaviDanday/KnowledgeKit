from pathlib import Path

from Chunking import chunk_text, extract_pdf_to_text
from Embedding import create_embedding
from Chromadb import store_chunks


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

        chunks = chunk_text(
            text,
            chunk_size=1000,
            chunk_overlap=200
        )

        print(f"Created {len(chunks)} chunks")

        # Embed each chunk
        for index, chunk in enumerate(chunks):
            embedding = create_embedding(chunk)

            all_chunks.append(chunk)
            all_embeddings.append(embedding)

            # Remember which document this chunk came from
            all_metadata.append({
                "source": file_path.name,
                "chunk_index": index
            })

            print(
                f"Embedded {file_path.name} "
                f"chunk {index + 1}/{len(chunks)}"
            )

    # Store everything together
    if all_chunks:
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