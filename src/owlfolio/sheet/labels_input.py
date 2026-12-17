"""The input sheet's and the lists sheet's Korean words; `labels_en` holds the English ones.

Words only: `labels` makes each table follow the language being built, under the
same name, and the sheets read it from there.
"""

from __future__ import annotations

#: The input sheet's own words.
INPUT: dict[str, str] = {
    "title": "입력",
    "sub": "거래는 이 시트에 적습니다. 구분을 고르면 적을 칸에만 색이 칠해집니다. 제목의 "
    "단추로 정렬하거나 값으로 거를 수 있습니다. ② 종목 설정과 ③ 목표 자산·넣을 금액은 설정 "
    "시트에 있습니다.",
    "trades": "① 거래 (한 줄씩, 순서는 상관없습니다)",
    "check": "자동 확인 · 입력·붙여넣기 금지",
    "blocked": "막힌 자동 열: ",
    "blocked_end": ". 그 열의 4행 아래 칸에 든 값을 지우세요.",
    "hidden_col": "(숨김)",
    "rows_note": "줄이 더 필요하면 {last}행을 오른쪽 클릭 → '위에 행 1개 삽입' "
    "(꾸밈·검사 따라옴)",
    "unknown_kind": "모르는 구분: 목록에서 고르기",
    "kind_warning": "목록에 없는 구분입니다. 목록에서 고르세요. 모르는 낱말이면 확인 칸에 안내가 "
    "나옵니다.",
    "unrated": "환율 없는 통화: 통화 칸 확인",
    # A minor unit in the Currency cell (#93), around the unit and its major currency:
    # `GBX: 통화 GBP, 금액도 GBP 로 적기`.
    "minor_a": ": 통화 ",
    "minor_b": ", 금액도 ",
    "minor_c": " 로 적기",
    "need_date": "날짜 필요",
    # Around "KRX:" and the six digits typed.
    "bare_code_start": "",
    "bare_code_end": " 처럼 (코스닥 KOSDAQ:)",
    "need_code": "종목코드 필요",
    # What to do, and that the row is left out of the totals until then, is a row of the
    # guide's "막힐 때" table (#110, decided 2026-12-05), here and for the exchange rows.
    "need_currency": "통화 모름: 통화 칸에 적기",
    "fx_currency": "외화 코드: 종목 칸에 적기",
    "fx_base": "는 외화 아님: 산·판 외화 적기",  # after the base's code
    "same_code": "종목과 통화가 같음: 하나 고치기",
    # A row whose currency another row of its code overrides (#293), around the one counted:
    # `통화 다름: 다른 줄의 GBP 로 계산`.
    "mixed_start": "통화 다름: 다른 줄의 ",
    "mixed_end": " 로 계산",
    "guessed": "통화 추정: ",
    "need_qty": "수량 필요",
    # A value in a cell the row's type does not use (#47), one per column.
    "no_code": "종목·외화 칸은 비웁니다",
    "no_cur": "통화 칸은 비웁니다",
    "no_qty": "수량 칸은 비웁니다",
    "no_amount": "금액 칸은 비웁니다",
    "no_fee": "수수료·세금 칸은 비웁니다",
    "no_to": "받는 계좌 칸은 비웁니다",
    "need_amount": "금액 필요",
    "short": "보유수량 부족",
    # A transfer (#75, decided 2026-12-07): its red messages, and a grey note.
    "need_account": "계좌 필요",
    "need_to": "받는 계좌 필요",
    "same_to": "받는 계좌가 같음: 다른 계좌 적기",
    "moved_short": "보낸 계좌에 수량 부족",
    # A sale of more than its own account holds, while enough is held in all (#75).
    "sold_short": "계좌에 수량 부족",
    "new_to": "처음 보는 계좌",
    # A merger, a spin-off or a demerger (#75, decided 2026-12-07): red, then a grey note.
    "need_old": "옛 종목 필요 (통화 칸)",
    "same_old": "새 종목과 옛 종목이 같음",
    "need_given": "내준 주식 수 필요 (금액 칸)",
    "need_ratio": "비율 필요 (금액 칸)",
    "bad_ratio": "비율: 0보다 크고 100%까지",
    "old_not_held": "옛 종목이 이 계좌에 없음",
    "fraction_start": "단주 ",  # the part of a share comes between
    "fraction_end": "주: 돈 받으면 매도",
    "at_today": "오늘 환율로 계산 (그 외화가 없음)",
    # A sale of a code, or a Sell currency, bought the same day with no Order numbers: the
    # buy was counted first (#47 piece 11a, decided 2026-12-05). A note, in grey.
    "same_day": "같은 날 사고팖: 산 것 먼저 계산",
    # Two rows share a hidden ID (#70, decided 2026-12-06): a note, in grey, last.
    "dup_id": "ID 중복: 앱이 새 ID 줌",
    # The same, on a row below the trades block, where the app writes nothing (#385).
    "dup_id_below": "ID 중복: 거래 구역 안으로 옮기기",
    "bad_order": "순서는 1~99 정수",  # the hidden Order column (B), red
    "order_error": "같은 날 순서: 1~99 정수",
    # "가진 것보다 480 USD 더 팖: …": the amount and currency come between.
    "over_start": "보유보다 ",
    "over_withdrawn": " 더 뺌",
    "over_sold": " 더 팖",
    "over_changed": " 더 바꿈",  # given by an exchange between two foreign currencies (#49)
    # "850 USD 그날 환율로 환전": a buy's shortfall, after its amount and currency (#47); at
    # today's rate only when the past rates have none for the day (#50).
    "dated_end": " 그날 환율로 환전",
    "converted_end": " 오늘 환율로 환전",
    "retry": "다시 적어 주세요",
    "date_error": "날짜를 2026-01-05 처럼 적습니다.",
    "number_error": "0 이상의 숫자를 적습니다.",
    "tickers": "② 종목 설정 (원할 때만. 종목코드를 적고 필요한 칸만 채웁니다)",
    "found": "거래에 나온 종목 (자동)",
    "no_quote": "시세 없음: 수동 현재가 적기",
    "not_traded": "거래에 없는 종목코드",
    "twice": "같은 종목코드가 두 번",
    "price_date_typed": "수동 현재가가 날짜 같음",
    "settings": "③ 목표 자산과 넣을 금액 (원할 때만)",
    "goal": "목표 자산 (¤)",
    "contribution": "이번에 넣을 금액 (¤)",
    "save_rates": "환율 저장: 앱이 구글의 마지막 환율을 이 시트에 저장해 둡니다. "
    "false 면 저장하지 않습니다",
    "risk_free": "무위험 수익률 (연). 샤프 계산에 씁니다. 벤치마크에는 배당이 없습니다",
    "risk_free_wrong": "-100% 에서 100% 사이의 수를 넣어 주세요 (예: 3%)",
    # The settings sheet's title and the line under it (#47).
    "settings_title": "설정",
    "settings_sub": "② 종목 설정과 ③ 목표 자산·넣을 금액을 적는 곳입니다. 원할 때만 적습니다. "
    "거래는 입력 시트에 적습니다.",
}  # fmt: skip

INPUT_TRADE_HEADS: tuple[str, ...] = (
    "날짜", "순서", "계좌", "ID", "구분", "종목·외화\n(환전은 외화)",
    "통화\n(돈의 통화;\n합병 등: 옛 종목)",
    "수량\n(환전은 외화 금액)", "금액\n(매매: 수수료·\n세금 전; 합병 등:\n주식 수·비율)",
    "수수료·세금",
    "받는 계좌\n(옮기기)", "메모", "확인", "입력 안내", "종목명", "단가\n(자동)",
    "정산금액\n(¤)", "실현손익\n(¤)", "확인 코드",
)  # fmt: skip

INPUT_TICKER_HEADS: tuple[str, ...] = (
    "종목코드", "종목명\n(바꿀 때만)", "자산군\n(바꿀 때만)", "목표 비중\n(선택)",
    "수동 현재가\n(시세 없을 때)", "가격 날짜\n(수동 현재가)", "확인",
)  # fmt: skip

INPUT_FOUND_HEADS: tuple[str, ...] = ("종목코드", "확인")

INPUT_SETTINGS_HEADS: tuple[str, ...] = ("항목", "값")

#: The lists sheet's own words.
LISTS: dict[str, str] = {
    "title": "환율과 목록",
    "sub": "다른 시트가 같이 쓰는 값을 모아 둔 곳입니다. 여기는 고치지 않습니다.",
    "h_currency": "통화\n(선택 목록)",
    "h_account": "계좌\n(거래에서)",
    "h_kind": "구분\n(적는 낱말)",
    "h_code": "코드",
    "h_class": "자산군\n(보유에서)",
    "h_option": "그래프 옵션",
    "h_value": "값",
    "h_rank": "순위",
    "h_rank_row": "보유 계산\n몇 번째 줄",
    "h_month": "월",
    "h_in": "넣은 돈",
    "h_realized": "실현손익",
    "h_income": "배당·이자",
    "h_year": "연도",
    "h_class_share": "자산군별 몫\n(큰 순서, 현금 포함)",
    "h_class_chart": "자산군 도넛\n(숫자로 옮김)",
    "h_signal_short": "눈여겨볼 것\n(짧은 문장)",
    "h_signals": "눈여겨볼 것",
    "h_parts": "번 돈의 구성",
    "h_part_share": "번 돈의 구성\n(몫)",
    "return_rate": "수익률 (번 돈 ÷ 넣은 돈)",
    "made": "번 돈 (총자산 - 넣은 돈, ¤)",
    "today_change": "오늘 변동 (¤)",
    "today_change_rate": "오늘 변동률 (주식만)",
    "track_cash": "현금까지 계산",
    "total": "총자산 (¤)",
    "net_in": "넣은 돈 (순입금, ¤)",
    "xirr": "연환산 수익률 (XIRR)",
    "sp500": "같은 기간 S&P 500",
    "kospi": "같은 기간 KOSPI",
    "bench": "고른 지수의 같은 기간 변화",
    "bench_name": "고른 지수의 이름",
    "bench_cur": "고른 지수의 통화",
    "bench_fx": "그 통화 환율의 변화 (오늘 / 첫 거래일)",
    "bench_note": "고른 지수 숫자의 표기",
    "note_own_pre": "",
    "note_own_post": " 기준",
    "note_conv_pre": "",
    "note_conv_post": " 환산",
    "note_unknown": "통화 모름",
    "note_no_close": "지난 종가 없음",
    "note_no_price": "지금 시세 없음",
    "from_peak": "고점 대비 (최근 5년)",
    "first_day": "첫 거래일",
    "twr": "시간가중 수익률 (최근 5년)",
    "max_drawdown": "최대 낙폭 (최근 5년)",
    "h_record": "옛 자산 기록",
    "warnings": "대시보드 경고 전체 (아래: 종류별)",
}  # fmt: skip
