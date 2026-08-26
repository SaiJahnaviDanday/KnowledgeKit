# Naive RAG

Naive Retrieval-Augmented Generation (RAG) is the simplest version of RAG:

1. split documents into chunks
2. embed the chunks
3. retrieve the most similar chunks for a query
4. send the query plus retrieved chunks to the LLM

It is called "naive" because it uses a direct similarity search without extra reranking, query rewriting, contextual compression, or evaluation loops.

## How This Project Uses Naive RAG

This repo follows the naive RAG pattern in a straightforward way:

- `backend/indexing.py` reads `.pdf` and `.txt` files from `Documents/`
- `backend/Chunking.py` splits text into chunk-sized pieces
- `backend/Embedding.py` creates embeddings for each chunk
- `backend/Chromadb.py` stores the chunks and vectors in local Chroma storage
- `backend/Retrieval.py` finds the top matching chunks for a user question
- `backend/messages.py` inserts the retrieved context into the prompt sent to the model

The UI in `frontend/` sends user messages to `backend/server.py`, which calls the chat flow and returns the response.

## Why It Is Useful

Naive RAG is a good baseline because it is easy to build and easy to debug.

It helps answer questions grounded in your documents without training a model from scratch.

## Limitations

Naive RAG also has predictable weaknesses:

- it can retrieve chunks that are only partially relevant
- it may waste tokens by sending too much context
- it can miss the exact document section the user intended
- it has no evaluation layer to measure retrieval quality
- it can fail when document text is messy or extracted poorly from PDFs

## Observations From This Project

### Scenario 1

The result looked relevant at first, but the retrieved context was partially cut off.

That means the search result was not always precise enough, and the final answer may be based on noisy context.

**Evidence**

![Scenario 1 result page showing the retrieved answer](image.png)

![Scenario 1 console log showing the retrieved context was cut off](image-1.png)

### Scenario 2

The query mentioned a specific title, but retrieval still brought back many extra chunks.

This shows a common naive RAG issue: semantic similarity can return too much context even when the question is specific.

**Evidence**

![Scenario 2 result page showing a title-specific response](image-2.png)

![Scenario 2 console log showing extra retrieved context and token usage](image-3.png)

### Scenario 3

PDF-to-text extraction produced a large amount of text for one query.

This is useful because it shows the pipeline works end-to-end, but it also highlights that PDF extraction can introduce noise and consume extra tokens.

**Evidence**

![Scenario 3 result page showing PDF-based response](image-4.png)

![Scenario 3 console log showing extracted PDF context](image-5.png)

## What This Means

The implementation is good for a first working RAG system, but it is not optimized.

If you wanted to improve it later, the next steps would be:

- better chunking strategy
- metadata-aware retrieval
- reranking
- context compression
- evaluation of answer quality and retrieval quality

## Summary

This project demonstrates a basic naive RAG pipeline over local documents.

It proves the core idea works, but it also shows why production RAG systems usually need more than plain embedding search.


