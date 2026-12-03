import pytest

from transcriber.metrics import ErrorCounts, edit_distance, score


@pytest.mark.parametrize(
    "ref,hyp,expected",
    [("", "", 0), ("abc", "abc", 0), ("abc", "", 3), ("", "ab", 2), ("kitten", "sitting", 3), ("flaw", "lawn", 2)],
)
def test_edit_distance(ref, hyp, expected):
    assert edit_distance(list(ref), list(hyp)) == expected


def test_wer_counts_substitution_deletion_insertion():
    c = score("میں گھر جا رہا ہوں", "میں گھر جا رہی")
    # one substitution (رہا -> رہی) and one deletion (ہوں) over five reference words
    assert c.word_edits == 2
    assert c.ref_words == 5
    assert c.wer == pytest.approx(0.4)


def test_perfect_transcript():
    c = score("یہ ایک جملہ ہے", "یہ ایک جملہ ہے")
    assert c.wer == 0 and c.cer == 0


def test_corpus_wer_weights_by_length():
    total = ErrorCounts()
    total.add(score("ایک", "دو"))  # 1 error / 1 word
    total.add(score("یہ بہت لمبا جملہ ہے جو صحیح ہے", "یہ بہت لمبا جملہ ہے جو صحیح ہے"))  # 0 / 8
    assert total.wer == pytest.approx(1 / 9)


def test_empty_reference_gives_zero():
    assert ErrorCounts().wer == 0.0
