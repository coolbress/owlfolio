"""The indexes the dashboard's market strip shows, one table (#48).

S&P 500 and NASDAQ are always shown, then the indexes of the base currency's market. The
strip has `SLOTS` places and the rate of the largest foreign currency held takes the last
one, so a base with more indexes than fit shows its first two. Which tickers Google Finance
answers for is seen in Google Sheets only (#4's import test); the pull request that changes
this table lists the ones to try.
"""

from __future__ import annotations

from typing import Final

#: Name and Google Finance ticker.
Index = tuple[str, str]

#: The places on the strip: the indexes, then one rate.
SLOTS: Final = 5
ALWAYS: Final[tuple[Index, ...]] = (
    ("S&P 500", "INDEXSP:.INX"),
    ("NASDAQ", "INDEXNASDAQ:.IXIC"),
)
#: The indexes of each base currency's market, in the order they are shown.
BASE_INDEXES: Final[dict[str, tuple[Index, ...]]] = {
    # No KOSDAQ: Google Finance gives no quote for any ticker of it, and no ETF stands in.
    "KRW": (("KOSPI", "KRX:KOSPI"),),
    "JPY": (("Nikkei 225", "INDEXNIKKEI:NI225"), ("TOPIX", "INDEXTOPIX:TOPIX")),
    "EUR": (
        ("Euro Stoxx 50", "INDEXSTOXX:SX5E"),
        ("DAX", "INDEXDB:DAX"),
        ("CAC 40", "INDEXEURO:PX1"),
    ),
    "USD": (("Dow", "INDEXDJX:.DJI"),),
}


#: The "same period" card's list (#48), in drop-down order; the first is the default. A name
#: is looked up here; what is not here, typed by hand, is taken as the ticker. Written into
#: the drop-down's rule, which is cut at 255 characters, so no name has a comma.
#: Name, ticker and the currency the index is quoted in (#48, piece 3): the change is shown
#: in the base by the pair of that currency and the base. A ticker typed by hand has its
#: currency guessed from its exchange, as a holding's is.
BENCHMARKS: Final[tuple[tuple[str, str, str], ...]] = (
    ("S&P 500", "INDEXSP:.INX", "USD"),
    ("NASDAQ", "INDEXNASDAQ:.IXIC", "USD"),
    ("Dow", "INDEXDJX:.DJI", "USD"),
    ("VT", "NYSEARCA:VT", "USD"),
    ("KOSPI", "KRX:KOSPI", "KRW"),
    ("Nikkei 225", "INDEXNIKKEI:NI225", "JPY"),
    ("TOPIX", "INDEXTOPIX:TOPIX", "JPY"),
    ("Euro Stoxx 50", "INDEXSTOXX:SX5E", "EUR"),
    ("DAX", "INDEXDB:DAX", "EUR"),
    ("CAC 40", "INDEXEURO:PX1", "EUR"),
)
DEFAULT_BENCHMARK: Final = BENCHMARKS[0][0]


def strip(base: str) -> tuple[Index, ...]:
    """The indexes the strip shows for `base`, in order, leaving the last place to the rate.
    When all of the base's indexes do not fit, its first two are shown."""
    own = BASE_INDEXES[base]
    if len(ALWAYS) + len(own) + 1 > SLOTS:
        own = own[:2]
    return (*ALWAYS, *own)
