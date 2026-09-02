from Embedding import create_embedding
from Chromadb import collection
import re
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from html import unescape
from html.parser import HTMLParser


def _normalize_text(text):
    return " ".join(text.split()).strip().lower()


def _is_relevant(distance, max_distance):
    return distance is not None and distance <= max_distance


def _distance_to_similarity(distance):
    if distance is None:
        return 0.0
    return 1.0 / (1.0 + distance)


def _tokenize_query(query):
    stopwords = {
        "a", "an", "about", "and", "are", "book", "books", "by", "for",
        "give", "me", "of", "on", "please", "recommend", "show", "some",
        "the", "to", "what", "which", "with", "tell", "how", "got", "from",
    }
    normalized_stopwords = {word.strip() for word in stopwords}
    return [
        token for token in re.findall(r"[A-Za-z0-9]+", query.lower())
        if token not in normalized_stopwords
    ]


def _chunk_matches_keywords(chunk_text, keywords):
    if not keywords:
        return set()

    normalized_chunk = chunk_text.lower()
    matched_keywords = {
        keyword
        for keyword in keywords
        if re.search(rf"\b{re.escape(keyword)}\b", normalized_chunk)
    }
    return matched_keywords


def search_keyword_context(query, max_chunks=3, source_filter=None):
    keywords = _tokenize_query(query)
    if not keywords:
        return ""

    results = collection.get(include=["documents", "metadatas"])
    documents = results.get("documents", [])
    metadatas = results.get("metadatas", [])

    matched_chunks = []
    seen_chunks = set()

    for document, metadata in zip(documents, metadatas):
        if source_filter and metadata.get("source", "").lower() != source_filter.lower():
            continue
        matched_keywords = _chunk_matches_keywords(document, keywords)
        minimum_matches = max(1, min(2, len(keywords)))
        if len(matched_keywords) < minimum_matches:
            continue

        normalized_document = _normalize_text(document)
        if normalized_document in seen_chunks:
            continue

        seen_chunks.add(normalized_document)
        matched_chunks.append(
            {
                "source": metadata.get("source", "unknown"),
                "chunk_index": metadata.get("chunk_index", "?"),
                "document": document,
                "keyword_matches": len(matched_keywords),
            }
        )

    matched_chunks.sort(key=lambda item: item["keyword_matches"], reverse=True)
    matched_chunks = matched_chunks[:max_chunks]

    context_parts = []
    for item in matched_chunks:
        context_parts.append(
            f"[Source: {item['source']} | Chunk: {item['chunk_index']} | Keyword Match]\n"
            f"{item['document']}"
        )

    return "\n\n---\n\n".join(context_parts)


def search_context(
    query,
    n_results=5,
    max_distance=1.2,
    max_chunks=3,
    source_filter=None,
    keyword_first=True,
):
    if keyword_first:
        keyword_context = search_keyword_context(
            query,
            max_chunks=max_chunks,
            source_filter=source_filter,
        )
        if keyword_context:
            return keyword_context

    query_embedding = create_embedding(query)

    query_kwargs = {
        "query_embeddings": [query_embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if source_filter:
        query_kwargs["where"] = {"source": source_filter}

    results = collection.query(
        **query_kwargs
    )

    documents = results["documents"][0] if results.get("documents") else []
    metadatas = results["metadatas"][0] if results.get("metadatas") else []
    distances = results["distances"][0] if results.get("distances") else []

    ranked_chunks = []
    seen_chunks = set()

    for document, metadata, distance in zip(documents, metadatas, distances):
        if not _is_relevant(distance, max_distance):
            continue

        normalized_document = _normalize_text(document)
        if normalized_document in seen_chunks:
            continue

        seen_chunks.add(normalized_document)
        source = metadata["source"]
        chunk_index = metadata.get("chunk_index", "?")
        ranked_chunks.append(
            {
                "distance": distance,
                "source": source,
                "chunk_index": chunk_index,
                "document": document,
            }
        )

    ranked_chunks.sort(key=lambda item: item["distance"])
    ranked_chunks = ranked_chunks[:max_chunks]

    if not ranked_chunks:
        return ""

    best_similarity = _distance_to_similarity(ranked_chunks[0]["distance"])
    if best_similarity < 0.45:
        return ""

    context_parts = []
    for item in ranked_chunks:
        context_parts.append(
            f"[Source: {item['source']} | Chunk: {item['chunk_index']} | Distance: {item['distance']:.4f}]\n"
            f"{item['document']}"
        )

    return "\n\n---\n\n".join(context_parts)


def search_web_context(query, max_results=3):
    def fetch(url):
        request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=10) as response:
            return response.read().decode("utf-8", errors="ignore")

    html = ""
    for search_url in (
        f"https://lite.duckduckgo.com/lite/?q={quote_plus(query)}",
        f"https://html.duckduckgo.com/html/?q={quote_plus(query)}",
    ):
        try:
            html = fetch(search_url)
            if html.strip():
                break
        except (URLError, HTTPError, TimeoutError, ValueError):
            continue

    if not html.strip():
        return ""

    class DuckDuckGoParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.results = []
            self._in_a = False
            self._current_href = ""
            self._current_text = []
            self._capture_snippet = False
            self._current_snippet = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "a":
                href = attrs.get("href", "")
                cls = attrs.get("class", "")
                if href and ("result__a" in cls or "result-link" in cls or "result-link__title" in cls):
                    self._in_a = True
                    self._current_href = href
                    self._current_text = []
            elif tag in ("a", "div", "td", "span"):
                cls = attrs.get("class", "")
                if "result__snippet" in cls or "result-snippet" in cls or "result__body" in cls:
                    self._capture_snippet = True
                    self._current_snippet = []

        def handle_endtag(self, tag):
            if tag == "a" and self._in_a:
                title = unescape(" ".join(self._current_text)).strip()
                if self._current_href or title:
                    self.results.append(
                        {
                            "href": self._current_href,
                            "title": title,
                            "snippet": "",
                        }
                    )
                self._in_a = False
                self._current_href = ""
                self._current_text = []
            elif tag in ("div", "td", "span") and self._capture_snippet:
                snippet = unescape(" ".join(self._current_snippet)).strip()
                if snippet and self.results:
                    self.results[-1]["snippet"] = snippet
                self._capture_snippet = False
                self._current_snippet = []

        def handle_data(self, data):
            if self._in_a:
                self._current_text.append(data)
            if self._capture_snippet:
                self._current_snippet.append(data)

    parser = DuckDuckGoParser()
    parser.feed(html)

    context_parts = []
    for item in parser.results[:max_results]:
        clean_title = re.sub(r"\s+", " ", item["title"]).strip()
        clean_href = item["href"].strip()
        clean_snippet = re.sub(r"\s+", " ", item["snippet"]).strip()
        if clean_title or clean_snippet:
            context_parts.append(
                f"[Web Source: {clean_title or 'Untitled'}]\n"
                f"URL: {clean_href}\n"
                f"{clean_snippet}"
            )

    if not context_parts:
        print("Web parser found no extractable results.")

    return "\n\n---\n\n".join(context_parts)
