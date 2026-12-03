from pathlib import Path

from transcriber.cli import build_parser, resolve


def test_cli_flags_override_config():
    args = build_parser().parse_args(["--input", "a.mp3", "--model", "small", "--formats", "txt"])
    cfg = {"asr": {"model": "large-v3", "beam_size": 3}, "output": {"dir": "elsewhere"}}
    settings, opts = resolve(args, cfg)
    assert settings.model == "small"
    assert settings.beam_size == 3
    assert opts["formats"] == ["txt"]
    assert opts["outdir"] == Path("elsewhere")


def test_defaults_without_config():
    args = build_parser().parse_args(["--input", "a.mp3"])
    settings, opts = resolve(args, {})
    assert (settings.model, settings.language, settings.compute_type) == ("large-v3", "ur", "int8")
    assert opts["normalize"] is True
    assert set(opts["formats"]) == {"txt", "srt", "docx", "html"}


def test_shipped_config_loads():
    import yaml

    cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yml").read_text(encoding="utf-8"))
    args = build_parser().parse_args(["--input", "a.mp3"])
    settings, opts = resolve(args, cfg)
    assert settings.vad_filter is True
    assert settings.initial_prompt is None
    assert opts["rtl_docx"] is True


def test_output_names_keep_dots_in_the_stem():
    from transcriber.cli import output_path

    assert output_path(Path("out"), "Lecture 1.5 - part 2", "txt") == Path("out") / "Lecture 1.5 - part 2.txt"


def test_version_flag(capsys):
    import pytest

    from transcriber import __version__

    with pytest.raises(SystemExit):
        build_parser().parse_args(["--version"])
    assert __version__ in capsys.readouterr().out
