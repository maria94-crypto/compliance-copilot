import hashlib

try:
    import tiktoken
    _ENCODER = tiktoken.get_encoding("cl100k_base")
except ImportError:
    _ENCODER = None


class ContextBuilder:
    """
    Construit un contexte juridique ? partir des r?sultats du retriever.
    Pr?serve les r?f?rences n?cessaires aux citations des sources.
    """

    def __init__(self, max_tokens=3000, max_chunks=8):
        if max_tokens <= 0:
            raise ValueError("max_tokens doit ?tre positif.")

        if max_chunks <= 0:
            raise ValueError("max_chunks doit ?tre positif.")

        self.max_tokens = max_tokens
        self.max_chunks = max_chunks

    def _count_tokens(self, text):
        if _ENCODER is not None:
            return len(_ENCODER.encode(text))

        return len(text.split())

    def _get_document_id(self, result):
        return result.get("document_id") or result.get(
            "metadata", {}
        ).get("document_id", "unknown")

    def _get_article_number(self, metadata):
        return metadata.get("article_number")

    def _get_pages(self, metadata):
        start = metadata.get(
            "page_start", metadata.get("start_page")
        )
        end = metadata.get(
            "page_end", metadata.get("end_page")
        )

        if start is None and end is None:
            return None

        if start == end or end is None:
            return str(start)

        return f"{start}-{end}"

    def _make_dedup_key(self, result):
        chunk_id = result.get("chunk_id")

        if chunk_id:
            return chunk_id

        document_id = self._get_document_id(result)
        metadata = result.get("metadata", {})
        article = self._get_article_number(metadata)
        text = result.get("text", "")

        fingerprint = hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()

        return (document_id, article, fingerprint)

    def build_context(self, results):
        """
        Returns:
            {
                "context": str,
                "sources": list,
                "token_count": int,
                "chunks_used": int,
                "chunks_skipped": int
            }
        """

        if not isinstance(results, list):
            raise TypeError("results doit ?tre une liste.")

        selected = []
        seen = set()

        for result in results:
            if not isinstance(result, dict):
                continue

            text = result.get("text", "")

            if not isinstance(text, str) or not text.strip():
                continue

            key = self._make_dedup_key(result)

            if key in seen:
                continue

            seen.add(key)
            selected.append(result)

        context_parts = []
        sources = []
        current_tokens = 0
        skipped = 0

        for result in selected:
            if len(sources) >= self.max_chunks:
                skipped += 1
                continue

            metadata = result.get("metadata", {})
            document_id = self._get_document_id(result)
            article_number = self._get_article_number(metadata)
            title = metadata.get("title")
            content_type = metadata.get("content_type", "unknown")
            pages = self._get_pages(metadata)
            text = result["text"].strip()

            source_id = f"S{len(sources) + 1}"

            lines = [
                f"[{source_id}]",
                f"Document: {document_id}",
                f"Type: {content_type}"
            ]

            if article_number is not None:
                lines.append(f"Article: {article_number}")

            if title:
                lines.append(f"Titre: {title}")

            if pages:
                lines.append(f"Pages: {pages}")

            lines.extend(["Texte juridique:", text])

            block = "\n".join(lines)
            block_tokens = self._count_tokens(block)

            if current_tokens + block_tokens > self.max_tokens:
                skipped += 1
                continue

            context_parts.append(block)
            current_tokens += block_tokens

            sources.append({
                "source_id": source_id,
                "document_id": document_id,
                "article_number": article_number,
                "title": title,
                "content_type": content_type,
                "pages": pages,
                "chunk_id": result.get("chunk_id"),
                "score": result.get("score"),
                "rrf_score": result.get("rrf_score"),
                "metadata": metadata,
                "text": text
            })

        return {
            "context": "\n\n".join(context_parts),
            "sources": sources,
            "token_count": current_tokens,
            "chunks_used": len(sources),
            "chunks_skipped": skipped
        }
