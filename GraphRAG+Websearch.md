# GraphRAG and Web Search

## 1. Purpose

The project started as a local hybrid RAG system. It searched indexed documents using keyword and semantic retrieval, then sent only relevant context to the LLM.

Two capabilities were added to handle broader questions:

1. Web search for information that is not stored locally or may have changed recently.
2. A lightweight GraphRAG layer for concept-based retrieval across multiple documents.

The graph layer is intentionally simple. It creates document, chunk, and concept nodes from the indexed chunks. It does not yet use an LLM to extract arbitrary entities and relationships.

## 2. Current Architecture

```text
Documents
   |
   v
PDF/TXT extraction and chunking
   |
   +--> ChromaDB: embeddings and document chunks
   |
   +--> graph_store.json: document, chunk, and concept graph

User query
   |
   +--> Explicit web intent ------> DuckDuckGo retrieval
   |
   +--> Research/relationship ----> Graph retrieval + semantic retrieval
   |
   +--> Book-only request --------> Books.txt filtered retrieval
   |
   +--> Other document request ---> Keyword + semantic retrieval
   |
   v
Grounded context sent to the LLM
```

## 3. Graph Construction

Graph construction is implemented in `backend/GraphRAG.py` and called from `backend/indexing.py`.

During indexing, each chunk creates:

- A document node, such as `document:LORA_LAN.pdf`.
- A chunk node containing the chunk text, source, and chunk index.
- Concept nodes for recognized terms such as `llm`, `transformer`, `lora`, `reasoning`, `rlhf`, `rag`, and `hallucination`.

The current edges are:

```text
chunk -> part_of -> document
chunk -> mentions -> concept
```

The graph is saved to `graph_store.json`. Running indexing rebuilds this file from the current document collection, so the graph and ChromaDB use the same source chunks.

## 4. Graph Retrieval

Graph retrieval is implemented by `search_graph_context()`.

The process is:

1. Normalize the user query.
2. Detect known concepts and aliases in the query.
3. Find chunk nodes connected to those concept nodes.
4. Score chunks by the number of matched concepts.
5. Return the highest-scoring chunks with source and chunk metadata.

For example, the query:

```text
tell me how LLMs improved from LoRA research
```

can identify the concepts `large language model`, `parameter efficient fine tuning`, and `reasoning`, then return chunks connected to those concepts.

The result is combined with semantic retrieval. This gives the LLM both a concept-focused context and supporting passages from the original documents.

## 5. Query Routing

Routing is handled in `backend/messages.py`.

### Web-search query

Prompts containing terms such as `search`, `latest`, `news`, `internet`, or `browse` use web retrieval. The returned result includes a title, URL, and snippet before it is sent to the LLM.

Example:

```text
search the web about Harness Engineering
```

### Graph query

Research and relationship questions containing terms such as `paper`, `article`, `research`, `improved`, `influenced`, or `evolved` use GraphRAG and semantic retrieval together.

Example:

```text
tell me how LLMs improved from research articles
```

### Book-only query

A direct request for books is filtered to `Books.txt` so unrelated PDF chunks do not replace the book recommendations.

Example:

```text
give me books about LLM
```

### Mixed query

A query that asks for an explanation and book suggestions searches both sources:

```text
tell me about LLMs and suggest books related to LLMs
```

The general knowledge base supplies the explanation, while `Books.txt` supplies the recommendations.

## 6. Scenario Evidence

### Scenario 1: Rejecting weak context

The original retrieval path could return a semantically similar but irrelevant chunk. The relevance cutoff was added so weak results are not placed in the LLM prompt.

![Weak retrieval returning irrelevant context](image-10.png)

When no chunk passes the confidence check, the model receives no document context and can safely respond that it does not know.

![No context sent after weak retrieval](image-11.png)

### Scenario 2: Book retrieval correction

The first book query did not search `Books.txt` correctly because natural-language words were treated as required keywords. Whole-word matching and source-aware retrieval were then added.

![Initial book query retrieval problem](image-12.png)

![Book retrieval after keyword-matching fix](image-13.png)

### Scenario 3: Separating explanation and recommendations

The first mixed query was mapped only to `Books.txt`, which was insufficient for explaining LLM concepts from the research PDF.

![Book-only result for a mixed query](image-14.png)

The routing was changed so an explanation context and a book context are retrieved separately.

![Mixed query before source combination](image-15.png)

![Combined explanation and book context](image-16.png)

![Final response using both contexts](image-17.png)

### Scenario 4: Graph plus semantic retrieval

Research documents were added to the collection, including LoRA, DeepSeek-R1, and an RAG survey. A relationship-oriented question then used the graph concept matches together with semantic passages.

![Graph-oriented research question and response](image-18.png)

The logs show the graph context being created first, followed by semantic context from the indexed documents.

![Graph and semantic retrieval logs](image-19.png)

The graph can return multiple source types when they share recognized concepts.

![Graph context from Books.txt](image-20.png)

![Semantic context from the LoRA research paper](image-21.png)

## 7. Execution Flow

### Indexing

Run:

```powershell
python backend/indexing.py
```

The indexing process:

1. Reads PDF and TXT files from `Documents`.
2. Extracts PDF text when needed.
3. Uses structured chunks for `Books.txt` and fixed-size chunks for other text.
4. Creates embeddings and stores chunks in ChromaDB.
5. Builds the concept graph from the same chunks.
6. Writes the graph to `graph_store.json`.

### Query execution

When the server receives a prompt:

1. `messages.py` classifies the query.
2. The selected retriever returns source-labeled context.
3. Weak or empty retrieval is not added to the prompt.
4. The context is appended to the request sent to the LLM.
5. The server reports time to first token and full response time.

## 8. Performance and Benefits

The graph is local JSON data, so concept lookup and chunk traversal are lightweight and do not require a network request. It can narrow the candidate chunks before the LLM sees them and can avoid sending broad, unrelated context.

The main latency still comes from embedding generation, web requests, and LLM generation. GraphRAG does not automatically make the complete response faster in this implementation because graph and semantic retrieval are both executed for graph queries. Its immediate benefit is more targeted multi-source context and clearer retrieval provenance.

Benefits in this project include:

- Concept-focused retrieval for research questions.
- Retrieval across several documents instead of one selected file.
- Source and chunk information attached to every result.
- Less irrelevant context sent to the LLM.
- Local graph lookup without an additional graph database service.
- Existing keyword, semantic, book, and web retrieval remain available.

## 9. Current Limitations

This is a first GraphRAG prototype. The graph currently uses a controlled concept vocabulary and does not automatically extract:

- Paper-to-paper influence.
- Author-to-paper relationships.
- Model-to-dataset relationships.
- Chronological research dependencies.
- Arbitrary entities not included in `backend/GraphRAG.py`.

Therefore, the current system should be described as:

> Lightweight concept-graph retrieval combined with hybrid RAG and web search.

A fuller GraphRAG implementation would add automatic entity and relationship extraction, graph-level multi-hop traversal, graph database persistence, and evaluation of relationship accuracy.

## 10. Re-indexing Requirement

Run indexing again whenever documents, chunking rules, or the concept vocabulary change:

```powershell
python backend/indexing.py
```

This regenerates `graph_store.json` and adds the current chunks to ChromaDB. If duplicate indexing is a concern, the next improvement should be deterministic chunk IDs and source-level replacement before adding new records.
