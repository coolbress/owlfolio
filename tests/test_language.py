"""The template is built in the language asked for, Korean or English (#36).

The words of each language are tables with the same keys: `labels` holds the
Korean ones, `labels_en` the English ones translated so far. A build reads the
table of its language; what is not translated yet stays Korean until the
pieces that translate it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.workbook import build_workbook
from test_kind_codes import formulas

#: The English sheet names, in the workbook's order (the check sheet last, in a sample).
ENGLISH_SHEETS = [
    "Dashboard", "Input", "Trade history", "Holdings", "Currencies", "Dividends",
    "Rebalance", "Performance", "Guide", "Check", "Trade calc", "Holding calc",
    "Currency calc", "Rates and lists",
]  # fmt: skip


@pytest.fixture(scope="module")
def english(tmp_path_factory: pytest.TempPathFactory) -> Workbook:
    path = Path(tmp_path_factory.mktemp("en")) / "en.xlsx"
    build_workbook(lang="en", sample=True).save(path)
    return load_workbook(path)


def test_an_english_build_names_every_sheet_in_english(english: Workbook) -> None:
    assert sorted(english.sheetnames) == sorted(ENGLISH_SHEETS)


def test_no_formula_of_an_english_build_names_a_korean_sheet(english: Workbook) -> None:
    """A reference to a sheet (`'이름'!` or `이름!`); the words of sentences not yet
    translated may still hold a sheet's Korean name."""
    refs = [f"'{n}'!" for n in labels.SHEET_NAMES.values()] + [
        f"{n}!" for n in labels.SHEET_NAMES.values() if " " not in n
    ]
    found = [(where, ref) for where, f in formulas(english) for ref in refs if ref in f]
    assert found == []


def test_an_english_build_offers_english_types_and_classes(english: Workbook) -> None:
    lists = [str(dv.formula1) for dv in english["Input"].data_validations.dataValidation]
    assert (
        '"Deposit,Withdrawal,Buy,Sell,Dividend,Interest,Buy currency,Sell currency,Split"' in lists
    )
    assert '"Korean stocks,Foreign stocks,ETF,Bonds,Options,Other"' in lists


#: The sheets whose words are English so far; each later piece adds its own.
TRANSLATED = (Sheet.TRADES, Sheet.HOLDINGS, Sheet.CURRENCIES, Sheet.LISTS, Sheet.CHECK)
#: Translated too, but the sample's example rows on them stay Korean until the
#: English sample data: they are read on a blank build.
TRANSLATED_BLANK = (Sheet.INPUT, Sheet.HISTORY)
HANGUL = re.compile("[가-힣ㄱ-ㆎ]")


def korean_in(book: Workbook, sheets: tuple[Sheet, ...]) -> list[tuple[str, str, str]]:
    """Each cell value or formula, validation list or message and conditional-format
    formula holding Hangul. The alias table keeps every language's type words, so that
    a type typed in Korean in an English sheet still finds its code."""
    aliases = layout.KIND_ALIASES
    kept = {f"{c}{r}" for c in "HI" for r in range(aliases.first_row, aliases.last_row + 1)}
    found = []
    for name in (labels_en.SHEET_NAMES[s] for s in sheets):
        ws = book[name]
        texts = [(c.coordinate, str(c.value or "")) for row in ws.iter_rows() for c in row]
        texts += [(str(v.sqref), f"{v.formula1} {v.error} {v.prompt}")
                  for v in ws.data_validations.dataValidation]  # fmt: skip
        texts += [(str(cf.sqref), f) for cf in ws.conditional_formatting
                  for rule in cf.rules for f in rule.formula]  # fmt: skip
        found += [(name, at, text) for at, text in texts if HANGUL.search(text)
                  and not (name == "Rates and lists" and at in kept)]  # fmt: skip
    return found


def test_the_translated_sheets_of_an_english_build_hold_no_korean(english: Workbook) -> None:
    assert korean_in(english, TRANSLATED) == []


def test_the_translated_input_and_history_of_a_blank_english_build_hold_no_korean() -> None:
    assert korean_in(build_workbook(lang="en"), TRANSLATED_BLANK) == []


def test_the_english_type_column_fits_its_longest_type() -> None:
    """The drop-down's arrow takes about six characters of the column (#36: `Sell
    currency` was cut off). A Korean build keeps its width; its digest says so."""
    longest = max(map(len, labels_en.KIND_NAMES.values()))
    width = build_workbook(lang="en")["Input"].column_dimensions["C"].width
    assert width >= longest + 6


def test_a_korean_build_is_still_korean() -> None:
    assert build_workbook(lang="ko").sheetnames[:3] == ["대시보드", "입력", "거래 내역"]


def test_an_unknown_language_is_refused_naming_both() -> None:
    with pytest.raises(ValueError, match=r"ko or en"):
        build_workbook(lang="fr")


def english_tables() -> list[str]:
    return [name for name in vars(labels_en) if name.isupper()]


@pytest.mark.parametrize("name", english_tables())
def test_each_english_table_has_the_korean_tables_keys(name: str) -> None:
    assert labels.keys_of(getattr(labels_en, name)) == labels.keys_of(getattr(labels, name))


def test_an_english_table_with_no_korean_table_stops_the_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(labels_en, "NO_SUCH_TABLE", {"x": "y"}, raising=False)
    with pytest.raises(ValueError, match="NO_SUCH_TABLE"):
        build_workbook(lang="en")


def test_a_missing_english_word_stops_the_build(monkeypatch: pytest.MonkeyPatch) -> None:
    short = {k: v for k, v in labels_en.SHEET_NAMES.items() if k != Sheet.GUIDE}
    monkeypatch.setattr(labels_en, "SHEET_NAMES", short)
    with pytest.raises(ValueError, match="SHEET_NAMES"):
        build_workbook(lang="en")
