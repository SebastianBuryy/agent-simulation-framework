"""Finds figures in a drafted text that the user never gave."""

import re

# 1,200 and 1.200 and 1 200 are one number, and so are 340 and 340.00.
_NUMBER = re.compile(r"\d{1,3}(?:[.,\u00a0\u202f ]\d{3})+(?!\d)|\d+(?:[.,]\d+)?")
_SEPARATOR = re.compile(r"[.,\u00a0\u202f ](?=\d{3}(?!\d))")


def invented_figures(text: str, source: str) -> list[str]:
    """The figures in `text` that `source` does not contain, as they are written in `text`."""
    given = {_plain(figure) for figure in _NUMBER.findall(source)}
    return [figure for figure in _NUMBER.findall(text) if _plain(figure) not in given]


def _plain(figure: str) -> str:
    whole, _, decimals = _SEPARATOR.sub("", figure).replace(",", ".").partition(".")
    decimals = decimals.rstrip("0")
    return f"{whole}.{decimals}" if decimals else whole
