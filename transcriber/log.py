"""Tiny coloured logger. Colours are skipped when output isn't a terminal."""

import sys

_COLOURS = {"info": "36", "ok": "32", "warn": "33", "error": "1;31"}


def _emit(level: str, msg: str) -> None:
    stream = sys.stderr if level in ("warn", "error") else sys.stdout
    if stream.isatty():
        stream.write(f"\033[{_COLOURS[level]}m{msg}\033[0m\n")
    else:
        stream.write(msg + "\n")
    stream.flush()


def info(msg: str) -> None:
    _emit("info", msg)


def ok(msg: str) -> None:
    _emit("ok", msg)


def warn(msg: str) -> None:
    _emit("warn", msg)


def error(msg: str) -> None:
    _emit("error", msg)
