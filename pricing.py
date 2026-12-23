from datetime import datetime, time, timedelta
from math import ceil


def calculate_fee(start, end, hourly_rate=50, daily_cap=300):
    """Charge each calendar day separately; each started hour is rounded up."""
    if end <= start:
        return 0, 0

    total_seconds = (end - start).total_seconds()
    total_hours = ceil(total_seconds / 3600)
    rate = int(hourly_rate)
    cap = int(daily_cap)
    total_fee = 0

    day = start.date()
    last_day = end.date()
    while day <= last_day:
        day_start = datetime.combine(day, time.min, tzinfo=start.tzinfo)
        next_day_start = datetime.combine(day + timedelta(days=1), time.min,
                                          tzinfo=start.tzinfo)
        segment_start = max(start, day_start)
        segment_end = min(end, next_day_start)
        seconds = max(0, (segment_end - segment_start).total_seconds())
        if seconds:
            billed_hours = ceil(seconds / 3600)
            total_fee += min(billed_hours * rate, cap)
        day += timedelta(days=1)

    return total_fee, total_hours
