"""Phase 2 / Block 2.1 — shift derivation tests.

Spec refs: Architecture §7.1.

Rules:
- Morning shift: 05:00 ≤ local_hour < 15:00 (Asia/Bangkok)
- Afternoon shift: 15:00 ≤ local_hour OR local_hour < 03:00 (i.e. 15:00–next-day 03:00)
- `submission_date` is the *calendar date the operational shift started on*:
  - For times 00:00–02:59 (afternoon-spillover-into-next-day), the submission_date
    is the PREVIOUS calendar day in Bangkok local time.
  - Otherwise, the current Bangkok calendar date.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest


@pytest.mark.parametrize(
    "iso_utc,expected_shift,expected_date",
    [
        # ---- Morning shift (05:00–15:00 Bangkok) ----
        # 05:00 Bangkok = 22:00 UTC the previous day
        ("2026-05-21T22:00:00+00:00", "morning", "2026-05-22"),
        # 09:00 Bangkok = 02:00 UTC same day
        ("2026-05-22T02:00:00+00:00", "morning", "2026-05-22"),
        # 14:59 Bangkok = 07:59 UTC
        ("2026-05-22T07:59:00+00:00", "morning", "2026-05-22"),
        # ---- Afternoon shift, same calendar day (15:00–23:59) ----
        # 15:00 Bangkok = 08:00 UTC
        ("2026-05-22T08:00:00+00:00", "afternoon", "2026-05-22"),
        # 22:00 Bangkok = 15:00 UTC
        ("2026-05-22T15:00:00+00:00", "afternoon", "2026-05-22"),
        # 23:59 Bangkok = 16:59 UTC
        ("2026-05-22T16:59:00+00:00", "afternoon", "2026-05-22"),
        # ---- Afternoon shift spilling into next calendar day (00:00–02:59) ----
        # 00:01 Bangkok next day = 17:01 UTC same day = previous calendar day in Bangkok shift
        ("2026-05-22T17:01:00+00:00", "afternoon", "2026-05-22"),
        # 02:59 Bangkok next day = 19:59 UTC same day
        ("2026-05-22T19:59:00+00:00", "afternoon", "2026-05-22"),
        # ---- Boundary at 03:00 Bangkok next day → afternoon ends, before morning starts ----
        # At 03:00 Bangkok which is "today" from 03:00–05:00, we still call it "afternoon"
        # of the previous calendar day per the spec (else: afternoon up to but not including 05:00 - 1 day).
        # Spec says morning starts at 05:00. So 03:00–05:00 is afternoon of the *previous* day.
        # 03:00 Bangkok = 20:00 UTC previous UTC day
        # On the very next day's 03:00, the underlying date in Bangkok is the next day.
        # Per spec "if shift == afternoon and hour < 3.0" — hour 3.0 is the boundary, exclusive.
        # So hour=3.0 is NOT in the "<3" branch → uses local date as-is.
        # 03:00 Bangkok = 20:00 UTC previous UTC day. Let's verify with explicit dates:
        # If now_bangkok = 2026-05-23 03:00 → hour=3.0, not <3 → submission_date = local date = 2026-05-23.
        # Shift is still afternoon since 3.0 is not in morning (which starts at 5.0).
        # 03:00 Bangkok 2026-05-23 = 20:00 UTC 2026-05-22
        ("2026-05-22T20:00:00+00:00", "afternoon", "2026-05-23"),
    ],
)
def test_shift_and_date_derivation(iso_utc: str, expected_shift: str, expected_date: str):
    from app.domain.shift import derive_shift_and_date

    now_utc = datetime.fromisoformat(iso_utc).astimezone(timezone.utc)
    shift, submission_date = derive_shift_and_date(now_utc)
    assert shift == expected_shift, f"At {iso_utc}: expected shift={expected_shift}, got {shift}"
    assert (
        submission_date.isoformat() == expected_date
    ), f"At {iso_utc}: expected date={expected_date}, got {submission_date.isoformat()}"


def test_shift_at_exactly_0500_is_morning():
    """05:00 sharp Bangkok = start of morning shift, inclusive."""
    from app.domain.shift import derive_shift_and_date

    # 05:00 Bangkok on 2026-05-22 = 22:00 UTC on 2026-05-21
    now_utc = datetime.fromisoformat("2026-05-21T22:00:00+00:00")
    shift, date_ = derive_shift_and_date(now_utc)
    assert shift == "morning"
    assert date_.isoformat() == "2026-05-22"


def test_shift_at_exactly_1500_is_afternoon():
    """15:00 sharp Bangkok = start of afternoon shift."""
    from app.domain.shift import derive_shift_and_date

    now_utc = datetime.fromisoformat("2026-05-22T08:00:00+00:00")
    shift, _ = derive_shift_and_date(now_utc)
    assert shift == "afternoon"
