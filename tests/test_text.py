from transcriber.text import normalize_for_scoring, normalize_urdu


def test_arabic_lookalikes_become_urdu_letters():
    # Arabic yeh (U+064A) and Arabic kaf (U+0643) -> Farsi yeh (U+06CC) and keheh (U+06A9)
    assert normalize_urdu("كيا") == "کیا"


def test_tatweel_and_extra_spaces_removed():
    assert normalize_urdu("  یہــ  ٹیسٹ   ہے ۔") == "یہ ٹیسٹ ہے۔"


def test_decomposed_madda_is_recomposed():
    assert normalize_urdu("آپ") == "آپ"


def test_scoring_ignores_punctuation_diacritics_and_digit_script():
    a = normalize_for_scoring("آپ کیسے ہیں؟ میں ۲۵ سال کا ہوں۔")
    b = normalize_for_scoring("آپ کَیسے ہیں میں 25 سال کا ہوں")
    assert a == b == "آپ کیسے ہیں میں 25 سال کا ہوں"


def test_empty_input():
    assert normalize_urdu("") == ""
    assert normalize_for_scoring("   ") == ""
