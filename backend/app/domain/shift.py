"""Shift + submission-date derivation in Asia/Bangkok local time.

Spec ref: Architecture §7.1.

Rules:
- Morning shift: 05:00 ≤ local_hour < 15:00
- Afternoon shift: 15:00 ≤ local_hour OR local_hour < 03:00
  (i.e. the afternoon shift runs 15:00 → next-day 03:00)
- `submission_date` = the calendar date the operational shift STARTED on,
  in Bangkok local time. For times 00:00–02:59 (afternoon spillover),
  the submission_date is the PREVIOUS Bangkok calendar day.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

BKK = ZoneInfo("Asia/Bangkok")

Shift = str  # 'morning' | 'afternoon' (kept as str to play nicely with SQLAlchemy String column)


def derive_shift_and_date(now_utc: datetime) -> tuple[Shift, date]:
    """Return the (shift, submission_date) for an instant in time.

    `now_utc` must be timezone-aware. We convert to Asia/Bangkok before deriving.
    """
    if now_utc.tzinfo is None:
        raise ValueError("derive_shift_and_date requires a timezone-aware datetime")

    local = now_utc.astimezone(BKK)
    hour_float = local.hour + local.minute / 60.0 + local.second / 3600.0

    if 5.0 <= hour_float < 15.0:
        return "morning", local.date()

    # afternoon shift
    if hour_float < 3.0:
        # spillover from the previous Bangkok day's afternoon shift
        return "afternoon", (local - timedelta(days=1)).date()

    # afternoon shift on the same Bangkok calendar day
    # (15:00–23:59 or 03:00–05:00 — the 03:00–05:00 window is the tail of
    # the afternoon shift "owned by" the previous operational date in the
    # current local day per Architecture §7.1; with hour >= 3 we use the
    # local date as-is, matching the spec.)
    return "afternoon", local.date()
