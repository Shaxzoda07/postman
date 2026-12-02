import re


def normalize_phone(phone: str) -> str:
    """+998 90 123-45-67 / 90 123 45 67 / 998901234567 -> +998901234567"""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 9:
        digits = "998" + digits
    return "+" + digits if digits else ""
