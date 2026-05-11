from __future__ import annotations

from datetime import date, datetime, time, timedelta

import numpy as np


QUARTER_WEIGHTS = {1: 0.85, 2: 1.05, 3: 0.95, 4: 1.25}


def seasonally_weighted_date(
    rng: np.random.Generator,
    start_date: date,
    end_date: date,
) -> datetime:
    total_days = (end_date - start_date).days
    offsets = np.arange(total_days + 1)
    dates = [start_date + timedelta(days=int(offset)) for offset in offsets]
    weights = np.array([QUARTER_WEIGHTS[((dt.month - 1) // 3) + 1] for dt in dates], dtype=float)
    weights /= weights.sum()
    chosen = dates[int(rng.choice(np.arange(len(dates)), p=weights))]
    chosen_time = time(hour=int(rng.integers(8, 18)), minute=int(rng.integers(0, 60)))
    return datetime.combine(chosen, chosen_time)


def clamp_datetime(value: datetime, floor: datetime, ceiling: datetime) -> datetime:
    if value < floor:
        return floor
    if value > ceiling:
        return ceiling
    return value


def business_day_offset(base: datetime, days: int) -> datetime:
    return base + timedelta(days=days)
