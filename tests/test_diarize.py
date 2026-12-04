from transcriber.asr import ASRSettings
from transcriber.diarize import asr_options


def test_config_settings_reach_whisperx():
    settings = ASRSettings(beam_size=3, condition_on_previous_text=False, initial_prompt="مشین لرننگ، ڈیٹا")
    assert asr_options(settings) == {
        "beam_size": 3,
        "best_of": 5,
        "condition_on_previous_text": False,
        "initial_prompt": "مشین لرننگ، ڈیٹا",
    }


def test_empty_prompt_is_left_out():
    assert "initial_prompt" not in asr_options(ASRSettings())
