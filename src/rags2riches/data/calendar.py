"""NYSE trading calendar."""

from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pandas_market_calendars as mcal

_NYSE = mcal.get_calendar("NYSE")


def _schedule(start: date, end: date) -> pd.DataFrame:
    return _NYSE.schedule(start_date=start, end_date=end)


def last_closed_session(now: datetime | None = None) -> date:
    """The most recent NYSE session whose closing bell has already rung."""
    now = now or datetime.now(timezone.utc)
    sched = _schedule(now.date() - timedelta(days=10), now.date())
    closed = sched[sched["market_close"] <= pd.Timestamp(now)]
    return closed.index[-1].date()


def is_session(day: date) -> bool:
    return not _schedule(day, day).empty


def sessions_between(after: date, until: date) -> list[date]:
    """Sessions d with after < d <= until."""
    if until <= after:
        return []
    return [ts.date() for ts in _schedule(after + timedelta(days=1), until).index]


def next_session_open(day: date) -> datetime:
    """Opening bell (UTC) of the first session after `day`."""
    nxt = next_session(day)
    return _schedule(nxt, nxt)["market_open"].iloc[0].to_pydatetime()


def next_session(day: date) -> date:
    sched = _schedule(day + timedelta(days=1), day + timedelta(days=10))
    return sched.index[0].date()
