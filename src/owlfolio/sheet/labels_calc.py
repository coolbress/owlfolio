"""The calculation sheets' Korean words; `labels_en` holds the English ones.

Words only: `labels` makes each table follow the language being built, under the
same name, and the sheets read it from there.
"""

from __future__ import annotations

#: The holdings calculation sheet's own words.
HOLDINGS_CALC: dict[str, str] = {
    "title": "보유 계산",
    "sub": "종목마다 수량, 원가, 평가금액을 계산하는 곳입니다. 여기는 고치지 않습니다.",
}  # fmt: skip

#: The trades calculation sheet's own words.
TRADES_CALC: dict[str, str] = {
    "title": "거래 계산",
    "sub": "입력 시트의 거래를 받아 와 계산하는 곳입니다. 여기는 고치지 않습니다. "
    "5행의 수식 하나가 열 전체를 채웁니다.",
    "unknown_code": "미등록 종목",
}  # fmt: skip

TRADES_CALC_HEADS: dict[str, str] = {
    "A": "날짜", "B": "계좌", "C": "구분", "D": "종목코드", "E": "통화\n(입력)", "F": "수량",
    "G": "금액", "H": "수수료·세금", "I": "받는 계좌\n(입력)", "J": "메모", "K": "종목명",
    "L": "통화", "M": "적용 환율", "N": "거래금액", "O": "정산금액", "P": "정산금액\n(¤)",
    "Q": "현금 변동", "R": "¤화 현금 변동\n(환전)", "S": "실현손익", "T": "실현손익\n(¤)",
    "U": "배당·이자\n(¤)", "V": "실현 환차손익\n(¤)", "W": "밖에서 오간 돈\n(¤)",
    "X": "보유수량\n(거래 뒤)", "Y": "원가\n(거래 뒤)", "Z": "원가\n(¤, 거래 뒤)", "AA": "월",
    "AB": "현금 순서\n(날짜, 번호, 구분, 줄)",
    "AC": "외화 잔고\n(거래 전)", "AD": "외화 잔고\n(거래 뒤)",
    "AE": "외화 원가\n(¤, 거래 뒤)", "AF": "오늘 환율로\n계산",
    "AG": "외화 잔고\n부호 바뀜", "AH": "외화 원가\n부호", "AI": "가진 것보다\n더 나감",
    "AJ": "외화 잔고 누적\n(환전 전)", "AK": "앞 매수가\n환전한 양", "AL": "모자라서\n환전한 양",
    "AM": "뗀 세금\n(¤)",
    "AN": "월 (숫자)",
    "AO": "수익률용\n날짜", "AP": "종목 순서\n(날짜, 번호, 구분, 줄)", "AQ": "연도",
    "AR": "얹는 외화 원가", "AS": "외화 비율 로그", "AT": "외화 다 씀", "AU": "외화 로그 누적",
    "AV": "외화 회차", "AW": "외화 가중 원가", "AX": "외화 원가\n(¤, 거래 전)", "AY": "수량 변화",
    "AZ": "보유수량\n(거래 전)", "BA": "남는 비율", "BB": "비율 로그", "BC": "전부 팖",
    "BD": "로그 누적", "BE": "회차", "BF": "가중 원가", "BG": "가중 원가\n(¤)",
    "BH": "원가\n(거래 전)", "BI": "원가\n(¤, 거래 전)", "BJ": "원가 변화",
    "BK": "원가 변화\n(¤)", "BL": "외화 원가 변화\n(¤)",
    "BM": "같은 날\n사고팖 안내",
    # An exchange between two foreign currencies (#49): the currency received.
    "BN": "받은 외화", "BO": "받은 금액", "BP": "받은 외화\n로그 누적", "BQ": "받은 외화\n회차",
    "BR": "받은 외화\n부호", "BS": "준 외화 원가\n(받은 것 빼고)", "BT": "넘어간 원가\n(¤)",
    "BU": "넘어간 원가\n가중",
    # A return of capital lowers the cost (#75).
    "BV": "원가 누적\n(비율 반영 전)", "BW": "0 밑으로\n못 가게 채움",
    "BX": "0 밑으로\n못 가게 채움\n(거래 전)",
    "BY": "원가 남는 비율\n(¤)", "BZ": "원가 비율 로그\n(¤)", "CA": "원가 다 씀\n(¤)",
    "CB": "원가 로그 누적\n(¤)", "CC": "원가 회차\n(¤)",
    # A transfer between two accounts (#75).
    "CD": "옮긴 수량", "CE": "옮긴 금액\n(¤)", "CF": "옮겨 받은\n계좌",
    "CG": "계좌\n수량 부족",
    # A corporate action (#75).
    "CH": "옛 종목", "CI": "거래의\n수량 변화", "CJ": "내준 수량", "CK": "옛 종목\n수량 변화",
    "CL": "옛 종목에\n남는 비율", "CM": "남는 비율\n로그", "CN": "원가 모두\n옮김",
    "CO": "거래의\n가중 원가", "CP": "거래의\n가중 원가 (¤)",
    "CQ": "옛 종목\n원가 변화", "CR": "옛 종목\n원가 변화 (¤)", "CS": "수량 잘못돼\n뺀 줄",
    "CT": "금액 없는\n앞선 줄", "CU": "그날 환율",
    "CV": "밖에서 오간 돈\n(그 통화)",
}  # fmt: skip

HOLDINGS_CALC_HEADS: dict[str, str] = {
    "A": "종목코드", "B": "종목명", "C": "통화", "D": "자산군", "E": "수동 현재가",
    "F": "보유수량", "G": "평균단가", "H": "현재가", "I": "오늘 등락", "J": "52주 위치",
    "K": "매입원가", "L": "평가금액", "M": "평가손익", "N": "수익률", "O": "환율",
    "P": "매입원가\n(¤)", "Q": "평가금액\n(¤)", "R": "평가손익\n(¤)", "S": "수익률\n(¤)",
    "U": "비중", "W": "오늘 변동\n(¤)", "X": "실현손익\n(¤)",
    "Y": "배당\n(¤)", "Z": "총손익\n(¤)", "AB": "평가금액\n순위", "AC": "52주 저가",
    "AD": "52주 고가", "AE": "시세 코드", "AF": "실시간 시세", "AG": "저장된 시세\n(스크립트)",
    "AH": "저장한 날\n(스크립트)", "AI": "저장 종목코드\n(스크립트)", "AJ": "저장 시세\n사용 중",
    "AL": "최근 12개월\n배당", "AM": "배당 순위", "AN": "총손익 순위", "AO": "보유 순번",
    "AP": "다 판 순번", "AQ": "구글 금융\n이름", "AR": "구글 금융\n통화", "AS": "적은 이름",
    "AT": "적은 자산군", "AU": "적은 통화", "AV": "종목 설정\n줄", "AW": "목표 비중",
    "AX": "통화\n(옛 종목 전)", "AY": "시세 없음\n(앱이 읽음)", "BA": "줄 번호",
}  # fmt: skip

#: The currency calculation sheet's own words; `heads` maps its column headings.
CURRENCY_CALC: dict[str, str] = {
    "title": "통화 계산",
    "sub": "통화마다 주식과 현금을 모으고 기준 통화로 평가하는 곳입니다. 여기는 고치지 않습니다.",
    "total": "합계",
    "top_foreign": "가장 큰 외화",
    "chosen_foreign": "고른 외화 (없으면 가장 큰 외화)",
    "view_rate": "다른 통화로 보기의 환율",
}  # fmt: skip

CURRENCY_CALC_HEADS: dict[str, str] = {
    "A": "통화", "B": "주식", "C": "현금", "D": "합계", "E": "환율 (¤)", "F": "¤화 평가",
    "H": "비중", "J": "현금\n환평가손익", "L": "¤화 자산", "M": "외화 자산",
    "N": "산 외화", "O": "쓴 ¤화", "P": "평균 산 환율", "Q": "판 외화", "R": "받은 ¤화",
    "S": "평균 판 환율", "T": "실현 환차손익", "U": "지금 환율", "V": "지금이\n산 환율보다",
    "W": "실시간 환율", "X": "저장된 환율\n(스크립트)", "Y": "저장 통화\n(스크립트)",
    "Z": "달러 거친\n환율", "AA": "마지막 환전의\n환율", "AB": "쓴 환전의\n날짜",
    "AC": "저장된 환율의\n날짜 (스크립트)", "AD": "쓴 저장 환율의\n날짜",
    "AE": "날짜 모르는\n저장 환율", "AF": "보이는 순서\n(기준 다음 큰 순)",
}  # fmt: skip

PAST_RATES: dict[str, str] = {
    "title": "지난 환율",
    "sub": "첫 거래 무렵부터 오늘까지 통화마다 하루 한 줄씩, 기준 통화로 친 환율입니다. 여기는 "
    "고치지 않습니다.",
    "h_day": "날짜",
    "h_rate": "환율 (¤)",
    "end": "환율은 이 줄 위까지 채워집니다.",
}  # fmt: skip

PAST_CLOSES: dict[str, str] = {
    "title": "지난 시세",
    "sub": "A3 의 날짜부터 오늘까지 종목마다 하루 한 줄씩, 그날의 종가입니다. A열의 위에서부터 "
    "100개까지 받습니다. 여기는 고치지 않습니다.",
    "h_code": "종목코드\n(가진 것 먼저)",
    "h_start": "종가를 받는\n첫 날짜",
    "h_day": "날짜",
    "h_close": "종가\n(종목 통화)",
    "end": "종가는 이 줄 위까지 채워집니다.",
}  # fmt: skip

DAILY_ASSETS: dict[str, str] = {
    "title": "날짜별 자산",
    "sub": "하루 한 줄씩, 그날까지의 거래를 그날의 종가와 환율로 친 총자산입니다. 마지막 줄은 "
    "오늘이고 지금 시세와 환율로 칩니다. 대시보드의 총자산과 다를 수 있습니다: 지난 시세가 없는 "
    "종목은 원가로 치고(직접 매긴 값 열), 가격 날짜가 없는 수동 현재가는 쓰지 않습니다. A3 은 날 "
    "수입니다. 여기는 고치지 않습니다.",
    "h_day": "날짜",
    "h_total": "총자산 (¤)",
    "h_net_in": "넣은 돈 (¤)",
    "h_by_hand": "직접 매긴 값 (¤)",
    "h_beyond": "100개 밖의\n종목 (¤)",
    "h_rate": "환율 (¤)",
    "h_cash": "현금 (¤)",
    "h_quoted": "종가로 친 값 (¤)",
    "h_hand": "직접 적은 가격\n또는 원가 (¤)",
    "h_put_in": "그날 넣은 돈 (¤)",
    "h_taken_out": "그날 뺀 돈 (¤)",
    "h_return": "하루 수익률",
    "h_index": "누적 지수",
    "h_peak": "지수 고점",
    "h_drawdown": "낙폭",
    "end": "날짜는 이 줄 위까지 채워집니다.",
}  # fmt: skip

#: The weekly assets sheet's own words; its headings are the daily sheet's (#494).
WEEKLY_ASSETS: dict[str, str] = {
    "title": "주별 자산",
    "sub": "날짜별 자산에서 한 주에 한 줄만 뽑았습니다: 일요일 줄과 마지막 줄(오늘)입니다. "
    "앱과 그래프가 읽습니다. 여기는 고치지 않습니다.",
    "end": "주는 이 줄 위까지 채워집니다.",
    "h_label": "그래프 날짜 글자",
}

#: The weekly benchmark sheet's own words (#495).
WEEKLY_BENCH: dict[str, str] = {
    "title": "주별 벤치마크",
    "sub": "고른 벤치마크를 주별 자산과 같은 주에 놓고, 내 시간가중수익률과 나란히 둡니다. "
    "두 수익률은 같은 날(첫 거래일과 5년 전 중 늦은 날)부터 셉니다. 여기는 고치지 않습니다.",
    "h_close": "벤치마크 종가",
    "h_bench": "벤치마크 누적",
    "h_mine": "내 누적",
    "h_label": "그래프 날짜 글자",
    "h_day": "날짜",
    "h_price": "지수 값",
    "h_rate": "환율",
    "h_stat": "지표",
    "h_portfolio": "내 것",
    "h_benchmark": "벤치마크",
    "h_difference": "차이",
    "s_cagr": "연환산 수익률 (CAGR)",
    "s_max_drawdown": "최대 낙폭",
    "s_drawdown": "현재 낙폭",
    "s_volatility": "변동성",
    "s_sharpe": "샤프",
    "s_worst_month": "가장 나쁜 달",
    "s_up_months": "오른 달 비율",
    "s_return": "누적 수익률",
    "end": "지수와 환율의 기록은 이 줄 위까지 채워집니다.",
}
