"""Canonical names (EN/AR) for regions, occupation groups (ISCO-08 major groups as used by GASTAT)
and economic activities (ISIC Rev.4 sections), with matching rules for the label variants found
in GASTAT workbooks across years."""

from __future__ import annotations

import re

REGIONS = {  # code: (English, Arabic)
    "RIY": ("Riyadh", "الرياض"), "MAK": ("Makkah", "مكة المكرمة"), "MAD": ("Madinah", "المدينة المنورة"),
    "QAS": ("Qassim", "القصيم"), "EAS": ("Eastern Province", "المنطقة الشرقية"), "ASI": ("Asir", "عسير"),
    "TAB": ("Tabuk", "تبوك"), "HAI": ("Hail", "حائل"), "NOR": ("Northern Borders", "الحدود الشمالية"),
    "JAZ": ("Jazan", "جازان"), "NAJ": ("Najran", "نجران"), "BAH": ("Al-Baha", "الباحة"), "JOU": ("Al-Jouf", "الجوف"),
}
_REGION_RULES = [("RIY", "riyad"), ("MAK", "mak"), ("MAD", "madin|medin"), ("QAS", "qas"), ("EAS", "east"),
                 ("ASI", "asir|aseer"), ("TAB", "tab"), ("HAI", "hail|ha'il|hael"), ("NOR", "north"),
                 ("JAZ", "jaz|jiz"), ("NAJ", "najr"), ("BAH", "bah"), ("JOU", "jou|jawf")]

OCCUPATIONS = {
    "1": ("Managers", "المديرون"), "2": ("Professionals", "الاختصاصيون"),
    "3": ("Technicians and associate professionals", "الفنيون والاختصاصيون المساعدون"),
    "4": ("Clerical support workers", "الموظفون المكتبيون"), "5": ("Service and sales workers", "عاملو الخدمات والمبيعات"),
    "6": ("Skilled agricultural, forestry and fishery workers", "العاملون المهرة في الزراعة والحراجة والصيد"),
    "7": ("Craft and related trades workers", "الحرفيون"), "8": ("Plant and machine operators and assemblers", "مشغلو الآلات والمجمعون"),
    "9": ("Elementary occupations", "المهن الأولية"), "0": ("Other / not specified", "مهن أخرى / غير محدد"),
}
_OCC_RULES = [("1", "^manager"), ("2", "^professional"), ("3", "technician"), ("4", "clerical"), ("5", "service and sales"),
              ("6", "agricultur"), ("7", "craft"), ("8", "plant|machine"), ("9", "elementary"), ("0", "other|not spec|unspec")]

ACTIVITIES = {
    "A": ("Agriculture, forestry and fishing", "الزراعة والحراجة وصيد الأسماك"), "B": ("Mining and quarrying", "التعدين واستغلال المحاجر"),
    "C": ("Manufacturing", "الصناعة التحويلية"), "D": ("Electricity, gas, steam and air conditioning", "الكهرباء والغاز"),
    "E": ("Water supply, sewerage and waste", "إمدادات المياه والصرف الصحي"), "F": ("Construction", "التشييد"),
    "G": ("Wholesale and retail trade", "تجارة الجملة والتجزئة"), "H": ("Transportation and storage", "النقل والتخزين"),
    "I": ("Accommodation and food services", "الإقامة والطعام"), "J": ("Information and communication", "المعلومات والاتصالات"),
    "K": ("Financial and insurance", "المالية والتأمين"), "L": ("Real estate", "العقارات"),
    "M": ("Professional, scientific and technical", "الأنشطة المهنية والعلمية والتقنية"),
    "N": ("Administrative and support services", "الخدمات الإدارية والدعم"), "O": ("Public administration and defence", "الإدارة العامة والدفاع"),
    "P": ("Education", "التعليم"), "Q": ("Human health and social work", "الصحة والعمل الاجتماعي"),
    "R": ("Arts, entertainment and recreation", "الفنون والترفيه"), "S": ("Other service activities", "أنشطة الخدمات الأخرى"),
    "T": ("Activities of households", "أنشطة الأسر المعيشية"), "U": ("Extraterritorial organizations", "المنظمات الدولية"),
    "Z": ("Other / not specified", "أنشطة أخرى / غير محدد"),
}
_ACT_RULES = [("A", "agricult"), ("B", "mining"), ("C", "manufactur"), ("D", "electric"), ("E", "water"), ("F", "construct"),
              ("G", "wholesale|retail"), ("H", "transport"), ("I", "accommodation"), ("J", "information"), ("K", "financ"),
              ("L", "real estate"), ("M", "professional|scientific"), ("N", "administrative and support"),
              ("O", "public admin"), ("P", "^education"), ("Q", "health"), ("R", "arts|entertain"), ("S", "other service"),
              ("T", "household"), ("U", "extraterritorial"), ("Z", "not spec|unspec|unknown|^other activ")]


def _match(label: str, rules) -> str | None:
    s = re.sub(r"[^a-z' ]", " ", str(label).lower())
    s = re.sub(r"\s+", " ", s).strip()
    for code, pat in rules:
        if re.search(pat, s):
            return code
    return None


def region_code(label: str) -> str | None:
    if re.search(r"total|source", str(label), re.I):
        return None
    return _match(label, _REGION_RULES)


def occupation_code(label: str) -> str | None:
    if re.search(r"^\s*total|source", str(label), re.I):
        return None
    return _match(label, _OCC_RULES)


def activity_code(label: str) -> str | None:
    if re.search(r"^\s*total|source", str(label), re.I):
        return None
    return _match(label, _ACT_RULES)


def free_code(label: str) -> str | None:
    """For dimensions without a fixed code list (age group, education level, activity group)."""
    s = re.sub(r"\s+", " ", str(label)).strip()
    if not s or re.search(r"^\s*source|^\*", s, re.I):
        return None
    return "TOTAL" if s.lower() == "total" else s


def dimension_code(dim: str, label: str) -> str | None:
    funcs = {"region": region_code, "occupation": occupation_code, "activity": activity_code}
    return funcs.get(dim, free_code)(label)
