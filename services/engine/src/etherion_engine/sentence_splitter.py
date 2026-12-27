from __future__ import annotations

import re


class SentenceSplitter:
    """Incrementally splits streamed text into complete sentences."""

    _ABBREVIATIONS = {
        "г.", "ул.", "д.", "стр.", "им.", "т.д.", "т.п.",
        "т.е.", "т.к.", "т.н.", "т.о.", "др.", "см.",
        "рис.", "стр.", "руб.", "коп.",
    }

    _CLOSING = '"\'»”’)]}'

    def __init__(self, max_chars: int = 240, *, split_clauses: bool = False) -> None:
        if isinstance(max_chars, bool) or not isinstance(max_chars, int) or max_chars < 1:
            raise ValueError("max_chars must be a positive integer")
        self._max_chars = max_chars
        self._split_clauses = split_clauses
        self._buffer = ""

    def feed(self, fragment: str) -> list[str]:
        if not isinstance(fragment, str):
            raise ValueError("fragment must be a string")

        if not fragment:
            return []

        self._buffer += fragment
        return self._extract_sentences()

    def flush(self) -> list[str]:
        remainder = self._buffer.strip()
        self._buffer = ""

        return [remainder] if remainder else []

    def reset(self) -> None:
        self._buffer = ""

    def _extract_sentences(self) -> list[str]:
        sentences = []

        while True:
            boundary = self._find_boundary()

            if boundary is None:
                # A long unpunctuated answer must not defer all speech to EOF.
                if len(self._buffer) <= self._max_chars:
                    break
                cut = self._buffer.rfind(" ", 0, self._max_chars + 1)
                if cut < 1:
                    cut = self._max_chars
                boundary = cut, cut

            end, next_start = boundary
            sentence = self._buffer[:end].strip()

            if sentence:
                sentences.append(sentence)

            self._buffer = self._buffer[next_start:].lstrip()

        return sentences

    def _find_boundary(self) -> tuple[int, int] | None:
        text = self._buffer
        length = len(text)

        for index, char in enumerate(text[:self._max_chars]):
            clause = self._split_clauses and index >= 32 and char in ",;:—"
            if char not in ".!?…。" and not clause:
                continue

            if char == "." and self._is_non_terminal_period(index):
                continue

            end = index + 1

            while end < length and text[end] in self._CLOSING:
                end += 1

            if end == length:
                continue

            if not text[end].isspace():
                continue

            next_start = end

            while next_start < length and text[next_start].isspace():
                next_start += 1

            return end, next_start

        return None

    def _is_non_terminal_period(self, index: int) -> bool:
        text = self._buffer

        if index > 0 and index + 1 < len(text):
            if text[index - 1].isdigit() and text[index + 1].isdigit():
                return True

        prefix = text[:index + 1]
        word_match = re.search(r"(?<!\w)([\w.]+)$", prefix)

        if word_match:
            word = word_match.group(1).lower()

            if word in self._ABBREVIATIONS:
                return True

            if len(word) == 2 and word[0].isalpha() and word[1] == ".":
                return True

        return False
