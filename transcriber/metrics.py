"""Word and character error rate.

WER = (substitutions + deletions + insertions) / words in the reference.
Corpus WER is computed from total edits over total reference words, not by averaging
per-file scores, so short clips don't get the same weight as long ones.
"""

from collections.abc import Sequence
from dataclasses import dataclass


def edit_distance(ref: Sequence, hyp: Sequence) -> int:
    """Levenshtein distance between two sequences, O(len(hyp)) memory."""
    if len(ref) < len(hyp):
        ref, hyp = hyp, ref
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, start=1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, start=1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1]


@dataclass
class ErrorCounts:
    word_edits: int = 0
    ref_words: int = 0
    char_edits: int = 0
    ref_chars: int = 0

    def add(self, other: "ErrorCounts") -> None:
        self.word_edits += other.word_edits
        self.ref_words += other.ref_words
        self.char_edits += other.char_edits
        self.ref_chars += other.ref_chars

    @property
    def wer(self) -> float:
        return self.word_edits / self.ref_words if self.ref_words else 0.0

    @property
    def cer(self) -> float:
        return self.char_edits / self.ref_chars if self.ref_chars else 0.0


def score(reference: str, hypothesis: str) -> ErrorCounts:
    """Edit counts for one utterance. Both strings should already be normalised."""
    ref_words, hyp_words = reference.split(), hypothesis.split()
    ref_chars, hyp_chars = list(reference.replace(" ", "")), list(hypothesis.replace(" ", ""))
    return ErrorCounts(
        word_edits=edit_distance(ref_words, hyp_words),
        ref_words=len(ref_words),
        char_edits=edit_distance(ref_chars, hyp_chars),
        ref_chars=len(ref_chars),
    )
