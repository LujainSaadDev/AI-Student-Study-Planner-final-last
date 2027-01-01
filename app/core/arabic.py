"""Arabic wording for numbers of minutes and days (dual and plural forms done right)."""


def _mins_word(n: int) -> str:
    if n == 1:
        return "دقيقة"
    if n == 2:
        return "دقيقتان"
    if 3 <= n <= 10:
        return f"{n} دقائق"
    return f"{n} دقيقة"


def ar_minutes(m: int) -> str:
    m = int(round(m))
    if m < 60:
        return _mins_word(m)
    h, r = divmod(m, 60)
    hours = "ساعة" if h == 1 else "ساعتان" if h == 2 else f"{h} ساعات" if h <= 10 else f"{h} ساعة"
    return f"{hours} و{_mins_word(r)}" if r else hours


def ar_days(d: float) -> str:
    d = int(round(d))
    if d <= 1:
        return "يوم"
    if d == 2:
        return "يومين"
    if d <= 10:
        return f"{d} أيام"
    return f"{d} يوماً"
