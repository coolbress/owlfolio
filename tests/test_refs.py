"""The formula building blocks write exactly the text the old builder wrote."""

from __future__ import annotations

import pytest

from owlfolio.sheet.refs import any_of, arr, down, normal_code, run, run_in, sheet


def test_sheet_prefix_is_quoted() -> None:
    assert sheet("거래 계산") == "'거래 계산'!"


def test_down_on_another_sheet_names_it_on_both_halves() -> None:
    assert down("D", 5, sheet("입력")) == ("'입력'!$D$5:INDEX('입력'!$D:$D,ROWS('입력'!$D:$D))")


def test_down_on_its_own_sheet_has_no_prefix() -> None:
    assert down("AB", 5) == "$AB$5:INDEX($AB:$AB,ROWS($AB:$AB))"


def test_down_over_several_columns_ends_on_the_last() -> None:
    assert down("A", 5, sheet("통화 계산"), "E") == (
        "'통화 계산'!$A$5:INDEX('통화 계산'!$E:$E,ROWS('통화 계산'!$E:$E))"
    )


def test_a_code_is_only_trimmed_and_upper_cased() -> None:
    assert normal_code("D5:D9") == "UPPER(TRIM(D5:D9))"


def test_arr() -> None:
    assert arr("ROW(A1)") == "=ARRAYFORMULA(ROW(A1))"


def test_run() -> None:
    assert run("Q", "L", "AB") == ('MAP(L,AB,LAMBDA(k,r,IF(k="",0,SUMIFS(Q,L,k,AB,"<="&r))))')
    assert run("Q", "L", "AB", "<") == ('MAP(L,AB,LAMBDA(k,r,IF(k="",0,SUMIFS(Q,L,k,AB,"<"&r))))')


def test_sheet_doubles_a_quote_in_the_name() -> None:
    assert sheet("O'Neil") == "'O''Neil'!"


def test_any_of_doubles_a_quote_and_refuses_no_values() -> None:
    assert any_of("C", 'a"b') == '(0+(C="a""b")>0)'  # one value: a number, not TRUE>0
    with pytest.raises(ValueError, match="at least one"):
        any_of("C")


def test_run_in_same_epoch() -> None:
    assert run_in("BF", "D", "BE", "AB") == (
        'MAP(D,BE,BE,AB,LAMBDA(k,e,b,r,IF(k="",0,SUMIFS(BF,D,k,BE,e,AB,"<="&r))))'
    )


def test_run_in_epoch_before() -> None:
    assert run_in("BF", "D", "BE", "AB", "<", "BC") == (
        'MAP(D,BE,BC,AB,LAMBDA(k,e,b,r,IF(k="",0,SUMIFS(BF,D,k,BE,e-b,AB,"<"&r))))'
    )


def test_any_of() -> None:
    assert any_of("C", "매수", "매도") == '((C="매수")+(C="매도")>0)'
