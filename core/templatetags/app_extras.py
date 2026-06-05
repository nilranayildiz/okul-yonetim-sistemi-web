from datetime import datetime, timezone
from django import template

register = template.Library()


def tarih_parse_et(value):
    if not value:
        return None

    if isinstance(value, datetime):
        return value

    text = str(value).strip()

    try:
        if text.endswith("Z"):
            text = text.replace("Z", "+00:00")

        dt = datetime.fromisoformat(text)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt
    except Exception:
        pass

    for fmt in ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"]:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue

    return None


@register.filter
def tr_tarih(value):
    dt = tarih_parse_et(value)

    if not dt:
        return "-"

    return dt.astimezone().strftime("%d.%m.%Y %H:%M")


@register.filter
def sure_doldu(value):
    dt = tarih_parse_et(value)

    if not dt:
        return False

    return datetime.now(timezone.utc) > dt.astimezone(timezone.utc)


@register.filter
def rol_yaz(value):
    roller = {
        "ADMIN": "Yönetici",
        "OGRETMEN": "Öğretmen",
        "OGRENCI": "Öğrenci",
        "VELI": "Veli",
    }

    return roller.get(value, value or "-")