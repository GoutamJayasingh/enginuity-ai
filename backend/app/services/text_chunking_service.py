
import re


def chunk_text(
    text: str,
    max_chars: int = 1000,
    overlap: int = 150
) -> list[str]:
    """
    Split text into overlapping chunks using word boundaries.
    """

    if not text or not text.strip():
        return []

    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero")

    if overlap < 0 or overlap >= max_chars:
        raise ValueError(
            "overlap must be non-negative and smaller than max_chars"
        )

    # Normalize unnecessary whitespace.
    text = re.sub(r"\s+", " ", text).strip()

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + max_chars, len(text))

        # Prefer ending at a word boundary.
        if end < len(text):
            boundary = text.rfind(" ", start, end)

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        # Move forward while retaining overlapping context.
        next_start = max(0, end - overlap)

        # Avoid starting in the middle of a word.
        next_boundary = text.find(" ", next_start, end)

        if next_boundary != -1:
            next_start = next_boundary + 1

        start = next_start

    return chunks
