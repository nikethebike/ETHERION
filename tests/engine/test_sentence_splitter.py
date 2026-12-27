import pytest

from etherion_engine import SentenceSplitter


def test_splits_multiple_sentences():
    splitter = SentenceSplitter()

    result = splitter.feed("Первое предложение. Второе предложение!")

    assert result == ["Первое предложение."]
    assert splitter.flush() == ["Второе предложение!"]


def test_waits_for_next_fragment_after_punctuation():
    splitter = SentenceSplitter()

    assert splitter.feed("Первое предложение.") == []
    assert splitter.feed(" Второе предложение.") == [
        "Первое предложение."
    ]


def test_handles_fragment_boundaries_inside_sentence():
    splitter = SentenceSplitter()

    result = []
    result.extend(splitter.feed("Привет"))
    result.extend(splitter.feed(", "))
    result.extend(splitter.feed("ETHERION! "))
    result.extend(splitter.feed("Как дела?"))

    assert result == ["Привет, ETHERION!"]
    assert splitter.flush() == ["Как дела?"]


def test_flush_returns_unfinished_sentence():
    splitter = SentenceSplitter()

    assert splitter.feed("Последнее предложение") == []
    assert splitter.flush() == ["Последнее предложение"]
    assert splitter.flush() == []


def test_does_not_split_decimal_numbers():
    splitter = SentenceSplitter()

    result = splitter.feed("Версия 3.14 готова. Следующий этап.")

    assert result == ["Версия 3.14 готова."]
    assert splitter.flush() == ["Следующий этап."]


@pytest.mark.parametrize(
    "abbreviation",
    ["т.д.", "т.е.", "т.п.", "г.", "ул."],
)
def test_does_not_split_common_abbreviations(abbreviation):
    splitter = SentenceSplitter()

    result = splitter.feed(
        f"Это сокращение {abbreviation} используется здесь. "
        "Следующее предложение."
    )

    assert result == [
        f"Это сокращение {abbreviation} используется здесь."
    ]


def test_handles_closing_quotes():
    splitter = SentenceSplitter()

    result = splitter.feed('Он сказал: «Привет!» Следующий текст.')

    assert result == ['Он сказал: «Привет!»']
    assert splitter.flush() == ["Следующий текст."]


def test_reset_discards_buffer():
    splitter = SentenceSplitter()

    splitter.feed("Незавершённый текст")
    splitter.reset()

    assert splitter.flush() == []


def test_rejects_non_string_fragment():
    splitter = SentenceSplitter()

    with pytest.raises(ValueError, match="fragment"):
        splitter.feed(123)


def test_handles_empty_fragments():
    splitter = SentenceSplitter()

    assert splitter.feed("") == []
    assert splitter.flush() == []


def test_long_text_splits_at_word_boundaries_before_end_of_stream():
    splitter = SentenceSplitter(max_chars=12)
    assert splitter.feed("one two three four five") == ["one two", "three four"]
    assert splitter.flush() == ["five"]


def test_long_token_is_bounded_and_preserved():
    splitter = SentenceSplitter(max_chars=8)
    text = "a" * 50
    chunks = splitter.feed(text) + splitter.flush()
    assert "".join(chunks) == text
    assert all(len(chunk) <= 8 for chunk in chunks)


def test_streaming_clause_boundary_requires_whitespace_and_enough_text():
    splitter = SentenceSplitter(split_clauses=True)
    prefix = "Да, измерено в г. Москве на дистанции 12,5 метра,"
    assert splitter.feed(prefix) == []
    assert splitter.feed(" теперь проверим ещё раз.") == [prefix]
    assert splitter.flush() == ["теперь проверим ещё раз."]
    assert SentenceSplitter().feed(prefix + " далее") == []


def test_clause_split_preserves_time_and_semicolon():
    splitter = SentenceSplitter(split_clauses=True)
    prefix = "Последний поезд отправляется ровно в 17:45;"
    assert splitter.feed(prefix + " завтра") == [prefix]
    assert splitter.flush() == ["завтра"]
