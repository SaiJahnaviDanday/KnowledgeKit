# Advanced + Hybrid RAG

This document describes the next step after the naive RAG implementation in this project.

The goal was to improve retrieval quality by combining:

- semantic search
- keyword search
- context optimization
- reranking

It also covers the chunking issue discovered while working with `Books.txt`.

## Why This Was Needed

The naive RAG pipeline worked, but it had a few problems:

- retrieved context sometimes included irrelevant chunks
- some queries returned too much text
- the final prompt used more tokens than necessary
- the fixed-size chunking strategy worked for plain text, but not for structured book entries

For example, `Books.txt` is not plain prose. It follows a structured pattern such as:

- title
- author
- summary
- price
- year

Because of that, fixed-size chunking can split a single book entry in the wrong place and cut off useful information.

## What I Improved

### 1. Hybrid Retrieval

I combined two retrieval strategies:

- semantic search for meaning-based matching
- keyword search for exact title or term matching

This helps when the query is very specific, especially for book names or author names.

### 2. Context Optimization

I added filtering to reduce noisy retrieved context.

This includes:

- removing weak matches
- removing duplicate chunks
- keeping only the strongest passages

### 3. Reranking

After retrieval, the context is ranked so the best chunks appear first.

This makes the prompt cleaner and reduces token waste.

### 4. Structured Chunking for `Books.txt`

I changed the chunking strategy for `Books.txt` so it is handled as structured data instead of generic plain text.

That means each book entry is treated more like a record than a long paragraph.

## Before And After

### Before Optimization

Before adding reranking and context optimization, the query took longer and the retrieved context was less focused.

![Before reranking and context optimization](image-6.png)

### After Optimization

After adding reranking, context optimization, and keyword search, the same type of query became more efficient.

![After reranking, context optimization, and keyword search](image-7.png)

This shows a lower time to first token and a lower full response time for that query type.

## Chunking Issue

Even after improving retrieval, I still noticed that some retrieved context was cut off.

That was not mainly a retrieval problem. It came from the chunking strategy itself.

The reason is:

- fixed-size chunking works reasonably well for plain text
- it is not ideal for structured files like `Books.txt`

If chunking breaks a book entry in the middle of its fields, then retrieval can only recover a partial record.

### Without Structured Chunking

This example shows the limitation of the older approach.

![Without structured chunking](image-8.png)

### With Structured Chunking

This example shows the improved result after using structured chunking for `Books.txt`.

![With structured chunking for Books.txt](image-9.png)

## Conclusion

The main issue was not only retrieval quality. The chunking strategy also mattered.

The final approach is better because it combines:

- semantic search
- keyword search
- reranking
- context optimization
- structured chunking for `Books.txt`

This makes the retrieved context cleaner, more relevant, and less likely to waste tokens.

