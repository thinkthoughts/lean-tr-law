"""RLT-LAW-001B / B05 — independent reference oracle.

Every function is derived from the statutory text (paraphrased in the docstring) and from the
real Gregorian calendar, NOT from the Lean definitions or tools/verify_golden.py. Exact
arithmetic uses fractions.Fraction; rounding is applied only where stated and reported
separately. Where the statutory text admits more than one reading, each reading is a
separate oracle variant so that interpretation is never silently fixed.
"""
from __future__ import annotations
from datetime import date, timedelta
from fractions import Fraction as F

# --- İş Kanunu 4857 m.17/2: notice periods ------------------------------------------------
# "İşi altı aydan az sürmüş olan işçi için ... iki hafta; altı aydan bir buçuk yıla kadar
#  sürmüş ... dört hafta; bir buçuk yıldan üç yıla kadar sürmüş ... altı hafta; üç yıldan
#  fazla sürmüş ... sekiz hafta". Reading A: "…e kadar" includes the upper bound
#  (18 and 36 months fall in the lower bracket). Reading B: the upper bound is exclusive.
def ihbar_A(months: int) -> int:
    if months < 6: return 14
    if months <= 18: return 28
    if months <= 36: return 42
    return 56

def ihbar_B(months: int) -> int:
    if months < 6: return 14
    if months < 18: return 28
    if months < 36: return 42
    return 56

# --- İş Kanunu 4857 m.53: annual paid leave ------------------------------------------------
# 1–5 years incl. 5: 14 days; more than 5 and less than 15: 20; 15 incl. and more: 26.
# ≤18 or ≥50 years of age: not less than 20. Underground work: +4 days (m.53/4).
# Less than one year of service: no entitlement (m.53/1 requires at least one year).
def izin(years: int, age: int, underground: bool) -> int:
    if years < 1: return 0
    base = 14 if years <= 5 else (20 if years < 15 else 26)
    if age <= 18 or age >= 50: base = max(base, 20)
    return base + (4 if underground else 0)

# --- TBK 6098 m.344 + geçici m.1 (Law 7409) / extension (Law 7456) -------------------------
# Increase may not exceed the 12-month average CPI change; contractual rate applies if lower.
# Residential leases: for renewal periods from 11.06.2022 to 01.07.2024 (inclusive) the
# increase may not exceed 25% of the previous year's rent.
CAP_START, CAP_END = date(2022, 6, 11), date(2024, 7, 1)

def kira_exact(old: int, contract: F, cpi: F, renewal: date | None, residential: bool) -> F:
    rate = min(contract, cpi)
    if residential and renewal is not None and CAP_START <= renewal <= CAP_END:
        rate = min(rate, F(25, 100))
    return old + old * rate

# --- KDV 3065 m.28 rates (BKK 2007/13033 as amended by CBK 7346, in force 10.07.2023) -------
KDV_CHANGE = date(2023, 7, 10)
def kdv_rate(kind: str, on: date) -> F:
    if kind == "reduced1": return F(1, 100)
    if kind == "reduced": return F(10, 100) if on >= KDV_CHANGE else F(8, 100)
    if kind == "general": return F(20, 100) if on >= KDV_CHANGE else F(18, 100)
    raise ValueError(kind)

# --- TMK 4721 m.495–499 (legal shares) and m.506 (reserved shares) -------------------------
# Spouse: with descendants 1/4; with parents' line 1/2; with grandparents' line 3/4; alone all.
# Reserved share: descendants 1/2 of legal share; each parent 1/4 of legal share; spouse: whole
# legal share when inheriting with descendants or parents' line, otherwise 3/4.
# Disposable portion = 1 − Σ reserved shares of the heirs actually inheriting.
def disposable(cls: str) -> F:
    spouse = {"birinci": F(1, 4), "ikinci": F(1, 2), "ucuncu": F(3, 4), "yalniz": F(1)}[cls]
    rest = 1 - spouse
    if cls == "birinci": reserved = spouse + rest * F(1, 2)
    elif cls == "ikinci": reserved = spouse + rest * F(1, 4)       # parents' line: 1/4 each of their share
    elif cls == "ucuncu": reserved = spouse * F(3, 4)              # grandparents have no reserved share
    else: reserved = spouse * F(3, 4)
    return 1 - reserved

def tenkis_exact(estate: int, disposition: int, cls: str) -> F:
    lim = estate * disposable(cls)
    return max(F(0), disposition - lim)

# --- Law 2429 national holidays + Saturday/Sunday; HMK m.93 rollover -----------------------
# Fixed holidays: 1 Jan, 23 Apr, 1 May, 19 May, 15 Jul, 30 Aug, 29 Oct (28 Oct afternoon is a
# half-day and treated as a working day). Religious holidays (Ramazan/Kurban Bayramı) move with
# the lunar calendar and are NOT modelled here (nor in the Lean model) — a stated limitation.
FIXED = {(1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29)}

def non_working(d: date) -> bool:
    return d.weekday() >= 5 or (d.month, d.day) in FIXED

def first_business_day(d: date) -> date:
    while non_working(d):
        d += timedelta(days=1)
    return d

def doy_to_date(year: int, doy: int) -> date:
    return date(year, 1, 1) + timedelta(days=doy - 1)

# --- ECHR Art. 35(1) as amended by Protocol No. 15, Art. 8(3) transitional rule -------------
# Four months from the final domestic decision if that decision is dated 1 Feb 2022 or later;
# otherwise six months. Months are calendar months (end-of-month clamped).
def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    from calendar import monthrange
    return date(y, m, min(d.day, monthrange(y, m)[1]))

def echr_in_time(final_decision: date, lodged: date) -> bool:
    months = 4 if final_decision >= date(2022, 2, 1) else 6
    return lodged <= add_months(final_decision, months)

# --- TKHK 6502 m.48/4 + Mesafeli Sözleşmeler Yönetmeliği: withdrawal ------------------------
# 14 days from delivery. If the consumer was not properly informed, the 14-day limit does not
# bind, but "in any case" the right ends one year after the end of the withdrawal period.
def withdrawal_ok(informed: bool, day: int) -> bool:
    return day <= 14 if informed else day <= 14 + 365

# --- TCK 5237 m.31 age brackets (age = completed years at the time of the act) ---------------
def tck31(age: int) -> str:
    if age < 12: return "ceza_sorumlulugu_yok"
    if age < 15: return "yas_12_15_indirim"
    if age < 18: return "yas_15_18_indirim"
    return "tam_ceza_ehliyeti"
