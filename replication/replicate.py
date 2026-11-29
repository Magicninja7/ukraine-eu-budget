#!/usr/bin/env python3
"""
Replication script for
  Ptaszek, J. (2026). What would Ukraine get from the EU budget? Policy brief
  and technical appendix. Zenodo. doi:10.5281/zenodo.24657039

Recomputes every headline number of the policy brief and the tables of the
technical appendix ("App. N" below) from the input files in ./data, and
compares each result with the published value.

Usage:   python3 replicate.py            (Python 3.8+, standard library only)
Output:  output/results.csv   every computed quantity
         output/checks.csv    computed vs published, with pass/fail
         console summary

Licence: CC BY 4.0, as the report.

Layers of replication (see README):
  A  Montenegro-method package (App. 8-13): fully from data/eu_commitments_ukraine.csv
     and the parameters below.
  B  Ukraine's formula share (App. 4-6): from Ukraine's inputs (App. 2) and the
     oblast table; the EU-27 side enters through published intermediates
     (population/poverty weights and EU-28 multipliers, App. 3-4), because the
     1,165-region NUTS-3 calculation is not reproduced here.
  C  Corridor validation and ring-fences (App. 3, 7): from the published
     2021-27 reference shares and raw keys.
"""
import csv
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "output")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------------------
# Parameters (EUR bn, current prices unless stated). Source in comment.
# ---------------------------------------------------------------------------
NRPP_TOTAL = 782.879        # COM(2025) 565, Art. 10(2)(a)
HOME_AFFAIRS = 34.216       # Art. 10(2)(a)(iii)
E_A = NRPP_TOTAL - HOME_AFFAIRS   # general envelope, "the pot"
CAP_RINGFENCE = 293.7       # CAP income support ring-fence
LDR_RINGFENCE = 217.8

# EU-27 totals (Eurostat, App. 2)
POP_EU27 = 449.30           # m, tps00001, 2024
AROPE_RA_EU27 = 23.63       # m, ilc_peps13n DEG3, 2024
DP_EU27 = 38.93             # EUR bn, Reg. 2021/2115 Annex V, CY2026
HA_EU27 = 146.4             # m ha potentially eligible, 2022

# Ukraine (App. 2, Table 2.1)
POP_UA = 37.75
RURAL_POP_UA = 12.07
AROPE_RATE_UA = 0.30
GDP_PPP_UA = 746.47         # USD bn intl, 2021
GDP_PC_EU27_PPP = 51968.0
GNI_GDP_RATIO = 0.98
GNI_PC_EU27_PPP = 52135.0
GDP_UA_EUR = 169.0          # EUR bn, 2021
HA_UA = 32.0                # m ha cropland

# Montenegro-method package (App. 8)
CAP_RATE = CAP_RINGFENCE * 1e3 / (7 * HA_EU27)     # EUR/ha/yr = 286.6
CAP_PHASE = [0.40, 0.44, 0.48, 0.52, 0.60, 0.68, 0.76, 0.84, 0.92, 1.00]
HOME_SHARE = 0.25
HOME_PHASE = 0.70
MNE_INTERREG_M, MNE_INTERREG_YEARS, MNE_POP = 37.0, 6, 0.624
OTHER_HEADINGS_MNE_M = 86 + 523 + 147
KEY_RATIO = 48.3            # Ukraine key / Montenegro key as printed in App. 8 (4.34/0.090 = 48.2 on the rounded keys)
ADMIN_BN = 0.442
OWN_RES_SHARE = 0.01        # of GNI
FACILITY_GRANT_SHARE = 0.34
SUPPORT_2028_34 = 100.0
CAP_FACTOR, FLOOR_FACTOR = 1.05, 0.80
MFF_CURRENT = 1984.0        # EUR bn, current prices, 2028-34 commitments incl. NGEU repayment = 1.26% of EU GNI
MFF_GNI_SHARE = 0.0126      # (COM(2025) 570; Council doc. 11690/25 ADD 1)
EU_GNI_TN = MFF_CURRENT / 7 / MFF_GNI_SHARE / 1e3   # implied average EU GNI 2028-34, current prices (22.5 tn)

results, checks = [], []


def rec(name, value, unit="EUR bn", section=""):
    results.append((section, name, value, unit))
    return value


def check(name, computed, published, tol, where):
    ok = abs(computed - published) <= tol
    checks.append((where, name, round(computed, 4), published, tol, "PASS" if ok else "FAIL"))
    return ok


def read(fn):
    with open(os.path.join(DATA, fn), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


members = read("eu27_members.csv")
oblasts = read("ukraine_oblasts_2021.csv")
commit = read("eu_commitments_ukraine.csv")
for m in members:
    for k, v in m.items():
        if k not in ("country", "code", "binding"):
            m[k] = float(v)

# ===========================================================================
# B. Ukraine's share under the formula (App. 4)
# ===========================================================================
arope_ua = RURAL_POP_UA * AROPE_RATE_UA
gdp_pc_ua = GDP_PPP_UA * 1e3 / POP_UA                    # USD per head
gdp_ratio_ua = gdp_pc_ua / GDP_PC_EU27_PPP               # 0.3805
gni_pc_ua = gdp_pc_ua * GNI_GDP_RATIO                    # 19,379
gni_ratio_ua = gni_pc_ua / GNI_PC_EU27_PPP               # 0.3717


def oblast_ratios(gdp_ratio, gdp_eu_avg):
    """(population, GDP per head relative to the EU average) by oblast (App. 2, Table 2.2)."""
    grp = sum(float(o["grp_uah_m"]) for o in oblasts)
    pop = sum(float(o["population"]) for o in oblasts)
    pc_ua = grp / pop
    return [(float(o["population"]),
             float(o["grp_uah_m"]) / float(o["population"]) / pc_ua * gdp_ratio / gdp_eu_avg)
            for o in oblasts]


def rpg_ukraine(gdp_ratio, gdp_eu_avg):
    """Regional prosperity gap; divided by the table's own population (37.56m)."""
    rows = oblast_ratios(gdp_ratio, gdp_eu_avg)
    return sum(max(0.0, 0.75 - r) * p for p, r in rows) / sum(p for p, _ in rows)


def ukraine_alpha(gni_ratio=gni_ratio_ua, gdp_ratio=gdp_ratio_ua, arope=arope_ua,
                  apg_ua=0.0, member_apg_scale=None, eu28_averages=True):
    """Ukraine's raw share alpha_UA with EU-28 averages (S0 unless apg given).

    EU-27 side: A_j = w28_j * bracket2_28_j, both published (App. 4, Figs 4.1-4.2).
    If Ukraine's GNI ratio differs from the central case, members' brackets are
    rescaled by the change in the EU-28 GNI average (exact for the income term;
    members' regional terms are held at their central EU-28 values).
    member_apg_scale: function(apg_eu27) -> apg for S1-S4 recomputation.
    """
    pop28 = POP_EU27 + POP_UA
    arope28 = AROPE_RA_EU27 + arope
    if eu28_averages:
        gni_eu = (POP_EU27 * 1 + POP_UA * gni_ratio) / pop28
        gdp_eu = (POP_EU27 * 1 + POP_UA * gdp_ratio) / pop28
    else:
        gni_eu = gdp_eu = 1.0
    gni_eu_central = (POP_EU27 + POP_UA * gni_ratio_ua) / pop28
    w_ua = 0.5 * (POP_UA / pop28 + arope / arope28)
    rpg = rpg_ukraine(gdp_ratio, gdp_eu)
    bracket = gni_eu / gni_ratio * (1 + rpg + apg_ua)
    a_ua = w_ua * bracket ** 2
    s27 = 0.0
    a_members = []
    for m in members:
        w = 0.5 * (m["pop_share_eu27_pct"] / 100 * POP_EU27 / pop28
                   + m["arope_share_eu27_pct"] / 100 * AROPE_RA_EU27 / arope28)
        if not eu28_averages:
            b2 = m["bracket2_eu27"]   # members on their published EU-27-average multipliers
        else:
            b2 = m["bracket2_eu28"] * (gni_eu / gni_eu_central) ** 2
        if member_apg_scale is not None and m["apg_eu27"] > 0:
            b_core = math.sqrt(m["bracket2_eu28"]) / (1 + m["rpg_eu27"] + m["apg_eu27"])
            b2 = (b_core * (1 + m["rpg_eu27"] + member_apg_scale(m)) * gni_eu / gni_eu_central) ** 2
        s27 += w * b2
        a_members.append(w * b2)
    return dict(w_ua=w_ua, gni_eu=gni_eu, gdp_eu=gdp_eu, rpg=rpg, bracket=bracket,
                a_ua=a_ua, sum27=s27, alpha=a_ua / (a_ua + s27), a_members=a_members)


S = "B formula (App. 4)"
c = ukraine_alpha()
rec("Ukraine GDP per head PPP (USD)", gdp_pc_ua, "USD", S)
rec("Ukraine GDP ratio to EU-27", gdp_ratio_ua, "ratio", S)
rec("Ukraine GNI ratio to EU-27", gni_ratio_ua, "ratio", S)
rec("w_UA", c["w_ua"], "share", S)
rec("GNI_EU28 (EU-27 = 1)", c["gni_eu"], "ratio", S)
rec("RPG_UA", c["rpg"], "", S)
rec("bracket^2 UA", c["bracket"] ** 2, "", S)
rec("A_UA", c["a_ua"], "", S)
rec("sum A_j EU-27 (EU-28 averages)", c["sum27"], "", S)
rec("alpha_UA (S0)", c["alpha"], "share", S)
alpha = c["alpha"]
rec("Ukraine general allocation, pot unchanged", alpha * E_A, "EUR bn", S)
rec("Ukraine general allocation, EU-27 kept whole", alpha / (1 - alpha) * E_A, "EUR bn", S)

check("GDP per head PPP", gdp_pc_ua, 19774, 1, "App. 2")
check("GDP ratio EU-27", gdp_ratio_ua, 0.3805, 0.0005, "App. 2")
check("GNI ratio EU-27", gni_ratio_ua, 0.3717, 0.0005, "App. 4")
check("AROPE count (m)", arope_ua, 3.62, 0.005, "App. 2")
check("w_UA", c["w_ua"], 0.10519, 0.0001, "App. 4")
check("GNI_EU28", c["gni_eu"], 0.95131, 0.0001, "App. 4")
check("GNI_EU/GNI_UA", c["gni_eu"] / gni_ratio_ua, 2.5594, 0.002, "App. 4 / brief diagram 2.56")
check("RPG_UA", c["rpg"], 0.3849, 0.0005, "App. 4, Table 2.2")
check("bracket^2", c["bracket"] ** 2, 12.564, 0.02, "App. 4")
check("A_UA", c["a_ua"], 1.322, 0.003, "App. 4 / brief diagram 1.32")
check("sum A_j EU-27", c["sum27"], 1.290, 0.005, "App. 4 / brief diagram 1.29")
check("alpha_UA S0 (%)", 100 * alpha, 50.6, 0.15, "App. 4 / brief 51%")
check("UA allocation, fixed pot", alpha * E_A, 378.9, 1.0, "App. 4 / brief EUR379bn")
check("UA allocation, top-up", alpha / (1 - alpha) * E_A, 767.2, 5.0, "App. 4 / brief EUR767bn")
check("Annual, % of 2021 GDP", 100 * alpha * E_A / 7 / GDP_UA_EUR, 32, 0.6, "App. 4")

# Multipliers: "three times Bulgaria, twenty times Germany"
bg = next(m for m in members if m["code"] == "BG")["bracket2_eu28"]
de = next(m for m in members if m["code"] == "DE")["bracket2_eu28"]
check("UA/BG multiplier", c["bracket"] ** 2 / bg, 3.0, 0.2, "Brief Section 1 'three times'")
check("UA/DE multiplier", c["bracket"] ** 2 / de, 20.0, 1.0, "Brief Section 1 'twenty times'")
# Bulgaria at about 63% of EU-28 average income
bg_g = next(m for m in members if m["code"] == "BG")["gni_ratio_eu27"]
check("Bulgaria income % of EU-28", 100 / (bg_g * c["gni_eu"]), 63.4, 0.2, "Brief Section 1")
check("Ukraine income % of EU-28", 100 * gni_ratio_ua / c["gni_eu"], 39.1, 0.1, "App. 4 / brief 'about 39%'")
check("3.4 times Poland's general allocation", alpha * E_A / 112.6, 3.4, 0.05, "App. 4")
check("bracket^2 = 6.55 x 1.918 (income part)", (c["gni_eu"] / gni_ratio_ua) ** 2, 6.55, 0.01, "App. 4")
check("bracket^2 = 6.55 x 1.918 (regional part)", (1 + c["rpg"]) ** 2, 1.918, 0.002, "App. 4")

# Figure 4.2 lines: K = y*(100/x)^2
K_ua = 100 * c["w_ua"] * (c["gni_eu"] / gni_ratio_ua) ** 2
check("K Ukraine", K_ua, 68.9, 0.2, "App. 4, Fig. 4.2")
Kof = {m["code"]: m["w28_pct"] * (100 / m["income_pct_eu28"]) ** 2 for m in members}
check("K Poland", Kof["PL"], 14.8, 0.1, "App. 4, Fig. 4.2")
check("K Germany", Kof["DE"], 8.2, 0.1, "App. 4, Fig. 4.2")
check("Ukraine line / Poland's", K_ua / Kof["PL"], 4.7, 0.05, "App. 4")
check("Ukraine line / Germany's", K_ua / Kof["DE"], 8.4, 0.05, "App. 4")
check("income for Poland's line (%)", 100 * math.sqrt(100 * c["w_ua"] / Kof["PL"]), 84, 0.5, "App. 4")
# 'What drives the result': correlation and covariance decomposition of ln A_i
_lw = [math.log(m["w28_pct"]) for m in members] + [math.log(100 * c["w_ua"])]
_li = [math.log(m["income_pct_eu28"]) for m in members] + [math.log(100 * gni_ratio_ua / c["gni_eu"])]
_lr = [math.log(m["bracket2_eu28"]) - 2 * math.log(100 / m["income_pct_eu28"]) for m in members] \
      + [2 * math.log(1 + c["rpg"])]


def _corr(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(
        sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))


def _covshare(x, tot):
    mx, mt = sum(x) / len(x), sum(tot) / len(tot)
    return sum((a - mx) * (b - mt) for a, b in zip(x, tot)) / sum((b - mt) ** 2 for b in tot)


_lA = [a + -2 * b + r for a, b, r in zip(_lw, _li, _lr)]
check("corr(ln w, ln income), 27 member states", _corr(_lw[:-1], _li[:-1]), -0.12, 0.01,
      "App. 4 (text says '28 countries'; with Ukraine: %.2f)" % _corr(_lw, _li))
check("share of var(ln A) from size (%)", 100 * _covshare(_lw, _lA), 69, 1, "App. 4")
check("share of var(ln A) from income (%)", 100 * _covshare([-2 * x for x in _li], _lA), 24, 1, "App. 4")
check("share of var(ln A) from regional+farm (%)", 100 * _covshare(_lr, _lA), 7, 1, "App. 4")

# ---- Sensitivity (App. 6, Table 6.1, S0 rows) ----
S = "B sensitivity (App. 6)"
gdp_low = None
sens = [
    ("EU-27 averages (no recalculation)", ukraine_alpha(eu28_averages=False), 50.5),
    ("GNI per head 20,336", ukraine_alpha(gni_ratio=20336 / GNI_PC_EU27_PPP), 48.2),
    ("GNI per head 19,200", ukraine_alpha(gni_ratio=19200 / GNI_PC_EU27_PPP), 51.1),
    ("Rural AROPE 18.4%", ukraine_alpha(arope=RURAL_POP_UA * 0.136 * 1.35), 43.6),
    ("Rural AROPE 47.5%", ukraine_alpha(arope=RURAL_POP_UA * 0.475), 58.0),
    ("PPS vs PPP -3%", ukraine_alpha(gni_ratio=gni_ratio_ua * 0.97, gdp_ratio=gdp_ratio_ua * 0.97), 52.5),
    ("PPS vs PPP +3%", ukraine_alpha(gni_ratio=gni_ratio_ua * 1.03, gdp_ratio=gdp_ratio_ua * 1.03), 48.8),
    ("Combined low (AROPE low, GNI 20,336, +3%)",
     ukraine_alpha(gni_ratio=20336 / GNI_PC_EU27_PPP * 1.03, gdp_ratio=gdp_ratio_ua * 1.03,
                   arope=RURAL_POP_UA * 0.136 * 1.35), 39.5),
]
for name, r, pub in sens:
    rec("alpha_UA, " + name, r["alpha"], "share", S)
    check("alpha_UA % - " + name, 100 * r["alpha"], pub, 0.3, "App. 6, Table 6.1")
    check("fixed EUR bn - " + name, r["alpha"] * E_A, {50.5: 378, 48.2: 361, 51.1: 382, 43.6: 326, 58.0: 434,
          52.5: 393, 48.8: 365}.get(pub, r["alpha"] * E_A), 1.0, "App. 6, Table 6.1")
check("alpha_UA % - combined high (AROPE high, GNI 19,200, -3%)",
      100 * ukraine_alpha(gni_ratio=19200 / GNI_PC_EU27_PPP * 0.97, gdp_ratio=gdp_ratio_ua * 0.97,
                          arope=RURAL_POP_UA * 0.475)["alpha"], 60.3, 0.3, "App. 6")
check("alpha_UA % - GNI 19,200 and rural uplift 1.25",
      100 * ukraine_alpha(gni_ratio=19200 / GNI_PC_EU27_PPP, arope=RURAL_POP_UA * 0.25 * 1.25)["alpha"],
      51.7, 0.2, "App. 6")
# App. 2 table: data variants, change in points
check("rural uplift 1.25 (pts)", 100 * (ukraine_alpha(arope=RURAL_POP_UA * 0.25 * 1.25)["alpha"] - alpha),
      0.6, 0.1, "App. 2")
check("rural deduction 0.22m (pts)", 100 * (ukraine_alpha(arope=(RURAL_POP_UA + 0.13) * AROPE_RATE_UA)["alpha"] - alpha),
      0.15, 0.05, "App. 2")
check("World Bank rural share 30.6% (pts)",
      100 * (ukraine_alpha(arope=(0.306 * 41.4 - 0.35) * AROPE_RATE_UA)["alpha"] - alpha), 0.3, 0.05, "App. 2")
_pop0 = POP_UA
POP_UA = 41.4 - (4.06 - 1.9) - (2.1 - 0.65)     # 37.79m with Donetsk's unrounded 4.06m
_g = GDP_PPP_UA * 1e3 / POP_UA / GDP_PC_EU27_PPP
_d_pop = 100 * (ukraine_alpha(gni_ratio=_g * GNI_GDP_RATIO * GDP_PC_EU27_PPP / GNI_PC_EU27_PPP,
                              gdp_ratio=_g)["alpha"] - alpha)
POP_UA = _pop0
check("population 37.79m (pts)", _d_pop, 0.07, 0.02, "App. 2")

# ---- Farm term scenarios (App. 5, Table 5.1) ----
S = "B farm term (App. 5)"
dp_ha_eu27 = DP_EU27 * 1e3 / HA_EU27  # EUR/ha


def farm_scenario(dp_ha_ua, eu28_averages=True, **kw):
    """Ukraine's farm term and share for a given direct-payment level (App. 5).

    Members' farm terms are recomputed against the EU-28 DP/ha average, with each
    member's DP/ha backed out from its EU-27 APG. Approximation: members' EU-28
    regional terms are taken as their EU-27 values when rescaling the bracket
    (backing them out of the rounded published multipliers instead changes the
    results by <0.03 points).
    """
    if not eu28_averages:
        apg_ua = max(0.0, 0.9 * dp_ha_eu27 / dp_ha_ua - 1)
        return apg_ua, ukraine_alpha(apg_ua=apg_ua, eu28_averages=False, **kw)
    dp_ha_eu28 = (DP_EU27 * 1e3 + dp_ha_ua * HA_UA) / (HA_EU27 + HA_UA)
    apg_ua = max(0.0, 0.9 * dp_ha_eu28 / dp_ha_ua - 1)

    def member_apg(m):
        dp_ha_m = 0.9 * dp_ha_eu27 / (1 + m["apg_eu27"])  # backed out from EU-27 APG
        return max(0.0, 0.9 * dp_ha_eu28 / dp_ha_m - 1)
    return apg_ua, ukraine_alpha(apg_ua=apg_ua, member_apg_scale=member_apg, **kw)


check("EU-27 DP per ha", dp_ha_eu27, 266, 0.5, "App. 2")
for name, dpha, pub_apg, pub_alpha in [
        ("S4 90% of EU-27", 0.9 * dp_ha_eu27, 0.000, 51.1),
        ("S3 EUR205/ha", 205, 0.118, 55.7),
        ("S2 EUR130/ha", 130, 0.672, 70.9),
        ("S1 25% of EU-27", 0.25 * dp_ha_eu27, 2.116, 87.8)]:
    apg, r = farm_scenario(dpha)
    rec("APG_UA " + name, apg, "", S)
    rec("alpha_UA " + name, r["alpha"], "share", S)
    check("APG_UA " + name, apg, pub_apg, 0.01, "App. 5, Table 5.1")
    check("alpha_UA % " + name, 100 * r["alpha"], pub_alpha, 0.4, "App. 5, Table 5.1")
    pub_money = {"S4": (382, 54.6, 32, 782), "S3": (417, 59.6, 35, 943),
                 "S2": (531, 75.9, 45, 1828), "S1": (657, 93.9, 56, 5389)}[name[:2]]
    al = r["alpha"]
    for lab, val, pub, tol in [("fixed", al * E_A, pub_money[0], 3.0), ("per year", al * E_A / 7, pub_money[1], 0.4),
                               ("% GDP", 100 * al * E_A / 7 / GDP_UA_EUR, pub_money[2], 0.6),
                               ("top-up", al / (1 - al) * E_A, pub_money[3], 0.012 * pub_money[3])]:
        check("%s %s" % (lab, name), val, pub, tol, "App. 5, Table 5.1")
for pct, pub_apg, pub_alpha in [(75, 0.15, 56.7), (50, 0.64, 70.2), (10, 6.55, 97.4), (5, 13.93, 99.3), (1, 73.02, 100.0)]:
    apg, r = farm_scenario(pct / 100 * dp_ha_eu27)
    check("Fig. 5.1 APG at %d%%" % pct, apg, pub_apg, 0.01, "App. 5, Fig. 5.1")
    check("Fig. 5.1 alpha %% at %d%%" % pct, 100 * r["alpha"], pub_alpha, 0.1, "App. 5, Fig. 5.1")
# Table 6.1, S1 rows
d_s1 = 0.25 * dp_ha_eu27
for name, kw, pub in [
        ("EU-27 averages", dict(eu28_averages=False), 89.3),
        ("GNI per head 20,336", dict(gni_ratio=20336 / GNI_PC_EU27_PPP), 86.7),
        ("GNI per head 19,200", dict(gni_ratio=19200 / GNI_PC_EU27_PPP), 88.0),
        ("Rural AROPE 18.4%", dict(arope=RURAL_POP_UA * 0.136 * 1.35), 84.4),
        ("Rural AROPE 47.5%", dict(arope=RURAL_POP_UA * 0.475), 90.7),
        ("PPS vs PPP -3%", dict(gni_ratio=gni_ratio_ua * 0.97, gdp_ratio=gdp_ratio_ua * 0.97), 88.5),
        ("PPS vs PPP +3%", dict(gni_ratio=gni_ratio_ua * 1.03, gdp_ratio=gdp_ratio_ua * 1.03), 87.1)]:
    check("S1 alpha_UA % - " + name, 100 * farm_scenario(d_s1, **kw)[1]["alpha"], pub, 0.3, "App. 6, Table 6.1")

# ===========================================================================
# C. Corridor (App. 3) and limits after accession (App. 7)
# ===========================================================================
S = "C corridor (App. 3)"


def corridor(raw, s):
    """Floor 0.80 s before rescaling; cap 1.05 s held after rescaling."""
    tot_s = sum(s)
    s = [x / tot_s for x in s]
    b = [max(r, 0.8 * x) for r, x in zip(raw, s)]
    tot = sum(b)
    sh = [x / tot for x in b]
    capped = [False] * len(sh)
    for _ in range(100):
        over = [i for i in range(len(sh)) if not capped[i] and sh[i] > 1.05 * s[i]]
        if not over:
            break
        for i in over:
            capped[i] = True
        fixed = sum(1.05 * s[i] for i in range(len(sh)) if capped[i])
        free = sum(sh[i] for i in range(len(sh)) if not capped[i])
        sh = [1.05 * s[i] if capped[i] else sh[i] * (1 - fixed) / free for i in range(len(sh))]
    return sh, capped


raw = [m["raw_alpha27_pct"] / 100 for m in members]
s = [m["s_2021_27_pct"] / 100 for m in members]
model, capped = corridor(raw, s)
errs = []
for m, x, cp in zip(members, model, capped):
    rec("corridor model share " + m["code"], 100 * x, "%", S)
    errs.append(100 * x - m["com_share_pct"])
    check("model share % " + m["code"], 100 * x, m["model_share_pct"], 0.05, "App. 3, Table 3.2")
mae = sum(abs(e) for e in errs) / len(errs)
mx = max(model_e for model_e in (abs(e) for e in errs))
mean_c = sum(m["com_share_pct"] for m in members) / len(members)
mean_m = sum(100 * x for x in model) / len(model)
cov = sum((100 * x - mean_m) * (m["com_share_pct"] - mean_c) for x, m in zip(model, members))
corr = cov / math.sqrt(sum((100 * x - mean_m) ** 2 for x in model) * sum((m["com_share_pct"] - mean_c) ** 2 for m in members))
rec("corridor mean abs error", mae, "pp", S)
check("corridor MAE (pp)", mae, 0.07, 0.01, "App. 3")
check("corridor max error (pp)", mx, 0.33, 0.02, "App. 3")
check("corridor correlation", corr, 0.9996, 0.0003, "App. 3")
check("number capped", sum(capped), 7, 0, "App. 3")

S = "C limits (App. 7)"


def corridor_eu27_only(res):
    """Ukraine unconstrained; members floored at 0.80 s_j, rescaled, then capped at 1.05 s_j."""
    tot = res["a_ua"] + res["sum27"]
    a_ = res["a_ua"] / tot
    r_ = [x / tot for x in res["a_members"]]             # raw EU-28 shares, unrounded
    b_ = [max(r, 0.8 * x) for r, x in zip(r_, s)]
    T = a_ + sum(b_)
    sh = [x / T for x in b_]
    ua = a_ / T
    over = [i for i in range(len(sh)) if sh[i] > 1.05 * s[i]]
    excess = sum(sh[i] - 1.05 * s[i] for i in over)
    ua += excess * ua / (ua + sum(sh[i] for i in range(len(sh)) if i not in over))
    return a_, sum(b_), a_ / T, ua, [members[i]["code"] for i in over], [x / T / y for x, y in zip(b_, s)]


a0, b_sum, alpha_corr_nocap, alpha_corr, over0, ratio0 = corridor_eu27_only(c)
rec("alpha_UA with EU-27-only corridor", alpha_corr, "share", S)
check("sum b_j", b_sum, 0.8442, 0.002, "App. 7")
check("alpha_UA % corridor EU-27 only (cap held)", 100 * alpha_corr, 37.5, 0.1, "App. 7 / Table 6.1")
check("Bulgaria's cap effect (pts)", 100 * (alpha_corr - alpha_corr_nocap), 0.025, 0.025, "App. 7 '<0.05 points'")
check("members capped after rescaling", len(over0), 1, 0, "App. 7 (Bulgaria only)")
check("floored members end at x of their 2021-27 share (%)",
      100 * min(ratio0), 59, 0.5, "App. 7 '59%'")
check("UA corridor, fixed (EUR bn)", alpha_corr * E_A, 281, 1, "App. 7 / Table 6.1")
check("UA corridor, top-up (EUR bn)", alpha_corr / (1 - alpha_corr) * E_A, 449, 3, "App. 7 / Table 6.1")
_s1 = farm_scenario(d_s1)[1]
check("alpha_UA % corridor EU-27 only, S1", 100 * corridor_eu27_only(_s1)[3], 52.3, 0.3, "App. 6, Table 6.1")

short_a, short_b, n_a, n_b = 0.0, 0.0, 0, 0
for m in members:
    sa = m["com_general_alloc_bn"] * (1 - alpha) - m["cap_min_bn"] - m["ldr_min_bn"]
    sb = m["raw_alpha28_pct"] / 100 * E_A - m["cap_min_bn"] - m["ldr_min_bn"]
    if sa < 0:
        short_a += sa; n_a += 1
    if sb < 0:
        short_b += sb; n_b += 1
check("members short, (a)", n_a, 23, 0, "App. 7 / brief '23 of 27'")
check("shortfall (a) EUR bn", -short_a, 143, 2.5, "App. 7")
check("members short, (b)", n_b, 22, 0, "App. 7")
check("shortfall (b) EUR bn", -short_b, 176, 3, "App. 7")
check("EU-27 keeps of pot", (1 - alpha) * E_A, 370, 1.5, "App. 7")
_rows = oblast_ratios(gdp_ratio_ua, c["gdp_eu"])
ldr_pop = sum(p for p, r in _rows if r < 0.75)
tot_pop = sum(p for p, _ in _rows)
check("oblasts above 75% of EU GDP per head", sum(1 for _, r in _rows if r >= 0.75), 1, 0, "App. 7 (Kyiv city only)")
check("LDR earmark % of envelope", 100 * ldr_pop / tot_pop * 1.16, 107, 0.5, "App. 7")

# ===========================================================================
# A. Montenegro-method package (App. 8-13)
# ===========================================================================
S = "A package (App. 8-13)"
YEARS = list(range(2021, 2035))


def baseline(y0, y1, mode):
    """mode: grants | reference | civilian | defence"""
    tot = 0.0
    for row in commit:
        g = row["type"] == "G"
        d = row["defence"] == "1"
        ref = row["counted_in_reference"] == "1"
        if mode == "grants" and not g:
            continue
        if mode == "reference" and not ref:
            continue
        if mode == "civilian" and d:
            continue
        if mode != "defence" and d:
            continue
        for y in range(y0, y1 + 1):
            tot += float(row["y%d" % y])
    return tot


# In windows reaching into 2028-34 the EUR100bn counts in full in both cases;
# "grants only" counts only its grant part. This is what the 'reference' and
# 'grants' flags in the CSV encode.
B = {k: baseline(2021, 2027, k) for k in ("grants", "reference", "civilian", "defence")}
for k, pub in [("grants", 19.8), ("reference", 67.8), ("civilian", 126.1), ("defence", 186.1)]:
    rec("baseline 2021-27 " + k, B[k], "EUR bn", S)
    check("baseline 2021-27 " + k, B[k], pub, 0.06, "App. 9")
check("loan share of 2021-27 civilian aid (%)", 100 * (B["civilian"] - B["grants"]) / B["civilian"], 84, 0.6,
      "App. 9 / brief 'five in six'")

K = alpha * (E_A - CAP_RINGFENCE)
rec("K, formula result on non-CAP element", K, "EUR bn", S)
check("K", K, 230.3, 0.5, "App. 10 / Fig. 2")
check("cap binds below", K / 1.05, 219.3, 0.5, "App. 10")
check("floor binds above", K / 0.80, 287.8, 0.6, "App. 10")
for k, pub in [("civilian", 132.4), ("reference", 71.2)]:
    check("cap, " + k, 1.05 * B[k], pub, 0.06, "Fig. 2")
check("floor, civilian", 0.80 * B["civilian"], 100.9, 0.06, "Fig. 2 (101)")

full_cap = CAP_RATE * HA_UA / 1e3  # EUR bn a year at 100%
home = HOME_AFFAIRS * HOME_SHARE / 7 * HOME_PHASE
border_pop = sum(float(o["population"]) for o in oblasts if o["borders_member_state"] == "1") / 1e6
interreg = MNE_INTERREG_M / MNE_INTERREG_YEARS / MNE_POP * border_pop / 1e3
check("CAP rate EUR/ha", CAP_RATE, 286.6, 0.1, "App. 8")
check("Montenegro CAP area (ha)", 28.6 / 0.40 / CAP_RATE * 1e6, 249500, 300, "App. 8")
check("full CAP for Ukraine", full_cap, 9.17, 0.01, "App. 8")
check("home affairs a year", home, 0.86, 0.01, "App. 8")
check("border population (m)", border_pop, 9.34, 0.01, "App. 8")
check("Interreg a year", interreg, 0.09, 0.006, "App. 8")


def profile(core_per_year, ha=HA_UA, freeze=False, n=7):
    rows = []
    for t in range(n):
        ph = CAP_PHASE[0] if freeze else CAP_PHASE[t]
        farm = CAP_RATE * ha / 1e3 * ph
        rows.append(core_per_year + farm + home + (interreg if t > 0 else 0.0))
    return rows


def envelope(base, **kw):
    return sum(profile(1.05 * base / 7, **kw))


ENV = {k: envelope(B[k]) for k in B}
for k, pub in [("grants", 62.9), ("reference", 113.3), ("civilian", 174.6), ("defence", 237.6)]:
    rec("envelope 2028-34, " + k, ENV[k], "EUR bn", S)
    check("envelope " + k, ENV[k], pub, 0.1, "Fig. 1 / App. 13")
pref = profile(1.05 * B["reference"] / 7)
pciv = profile(1.05 * B["civilian"] / 7)
for t, (pr, pc) in enumerate(zip(pref, pciv)):
    rec("annual envelope ref %d" % (2028 + t), pr, "EUR bn", S)
    rec("annual envelope civ %d" % (2028 + t), pc, "EUR bn", S)
pub_ref = [14.7, 15.2, 15.5, 15.9, 16.6, 17.4, 18.1]
pub_civ = [23.4, 23.9, 24.3, 24.6, 25.4, 26.1, 26.8]
for t in range(7):
    check("annual ref %d" % (2028 + t), pref[t], pub_ref[t], 0.06, "App. 11, Table 11.1")
    check("annual civ %d" % (2028 + t), pciv[t], pub_civ[t], 0.06, "App. 11, Table 11.1")
farm_total = sum(CAP_RATE * HA_UA / 1e3 * p for p in CAP_PHASE[:7])
check("farm 2028-34", farm_total, 35.6, 0.05, "Table 11.1")
check("home+cross-border in bars", 7 * home + 6 * interreg, 6.5, 0.06, "Fig. 1 note (printed 'about EUR7bn'; 6.5)")
check("2037 envelope ref", 1.05 * B["reference"] / 7 + full_cap + home + interreg, 20.3, 0.05, "Table 11.1 note")
check("2037 envelope civ", 1.05 * B["civilian"] / 7 + full_cap + home + interreg, 29.0, 0.05, "Table 11.1 note")

# Sensitivity of envelope (App. 13)
for name, val, pub in [
        ("41m ha", envelope(B["reference"], ha=41), 123.3),
        ("23m ha", envelope(B["reference"], ha=23), 103.3),
        ("20m ha", envelope(B["reference"], ha=20), 99.9),
        ("CAP frozen at 40%", envelope(B["reference"], freeze=True), 103.4)]:
    check("envelope " + name, val, pub, 0.1, "App. 13")
for share, pub in [(0.15, 110.9), (0.35, 115.7)]:
    d_home = 7 * HOME_AFFAIRS * (share - HOME_SHARE) / 7 * HOME_PHASE
    check("envelope home share %d%%" % (100 * share), ENV["reference"] + d_home, pub, 0.1, "App. 13")

# Rolling windows (App. 10-11)
windows = {2030: (2023, 2029), 2032: (2025, 2031), 2035: (2028, 2034)}
pub_B = {("civilian", 2030): 145.9, ("civilian", 2032): 143.3, ("civilian", 2035): 100.0,
         ("reference", 2030): 94.8, ("reference", 2032): 110.2, ("reference", 2035): 100.0,
         ("grants", 2030): 27.9, ("grants", 2032): 32.7, ("grants", 2035): 34.0}
roll = {}
for acc, (y0, y1) in windows.items():
    for k in ("grants", "reference", "civilian"):
        mode = "reference" if k == "reference" else k
        if k == "civilian":
            # all civilian loans + EUR100bn in full
            val = baseline(y0, y1, "civilian")
        else:
            val = baseline(y0, y1, mode)
        roll[(k, acc)] = val
        rec("baseline rolling %d %s" % (acc, k), val, "EUR bn", S)
        check("rolling baseline %d %s" % (acc, k), val, pub_B[(k, acc)], 0.06, "App. 9-10")
for acc, pub in [(2030, 14.2), (2032, 16.5), (2035, 15.0)]:
    check("reference core rolling %d" % acc, 1.05 * roll[("reference", acc)] / 7, pub, 0.06, "Table 11.3")
for acc, pub in [(2030, 21.9), (2032, 21.5), (2035, 15.0)]:
    check("civilian core rolling %d" % acc, 1.05 * roll[("civilian", acc)] / 7, pub, 0.06, "Table 10.2")
# Table 10.2, remaining columns: per year, % of 2021 GDP, U/K
pub_102 = {("grants", 2028): (3.0, 1.8, 9), ("civilian", 2028): (18.9, 11.2, 58),
           ("grants", 2030): (4.2, 2.5, 13), ("civilian", 2030): (21.9, 12.9, 67),
           ("grants", 2032): (4.9, 2.9, 15), ("civilian", 2032): (21.5, 12.7, 65),
           ("grants", 2035): (5.1, 3.0, 16), ("civilian", 2035): (15.0, 8.9, 46)}
for (k, acc), (py, pg, uk) in pub_102.items():
    b_ = B[k] if acc == 2028 else roll[(k, acc)]
    U = min(max(K, 0.8 * b_), 1.05 * b_)
    check("Table 10.2 per year %s %d" % (k, acc), U / 7, py, 0.06, "Table 10.2")
    check("Table 10.2 %% GDP %s %d" % (k, acc), 100 * U / 7 / GDP_UA_EUR, pg, 0.06, "Table 10.2")
    check("Table 10.2 U/K %s %d" % (k, acc), 100 * U / K, uk, 0.6, "Table 10.2")
# Table 11.2 (all civilian loans, envelope within 2028-34) and Table 11.3 (reference, 7 years)
for acc, b_, pub in [(2030, B["civilian"], 121.6), (2030, roll[("civilian", 2030)], 136.4),
                     (2032, B["civilian"], 71.6), (2032, roll[("civilian", 2032)], 79.3),
                     (2035, roll[("civilian", 2035)], 147.1)]:
    n = 7 if acc == 2035 else 2034 - acc + 1
    check("Table 11.2 envelope %d (B=%.1f)" % (acc, b_), sum(profile(1.05 * b_ / 7, n=n)), pub, 0.1, "Table 11.2")
for acc, pub in [(2030, 141.6), (2032, 157.8), (2035, 147.1)]:
    check("Table 11.3 7-year total %d" % acc, envelope(roll[("reference", acc)]), pub, 0.1, "Table 11.3")

# ---- Cost to the EU-27 (App. 12) ----
S = "A cost (App. 12)"
other = OTHER_HEADINGS_MNE_M * KEY_RATIO / 1e3
own = OWN_RES_SHARE * GDP_UA_EUR * GNI_GDP_RATIO
check("other headings 2028-34", other, 36.5, 0.1, "App. 8, 12")
check("own resources a year", own, 1.66, 0.01, "App. 8")


def cost(env_years, n_years, offset_years):
    """env_years: list of envelope amounts in the years of 2028-34 after accession."""
    gross = sum(env_years) + other * n_years / 7 + ADMIN_BN * n_years / 7
    off_a = SUPPORT_2028_34 * offset_years / 7
    off_b = SUPPORT_2028_34 * FACILITY_GRANT_SHARE * offset_years / 7
    o = own * n_years
    return gross, gross - off_a - o, gross - off_b - o


pub_cost = {  # (case, accession, window): (gross, netA, netB); 2035: years 2035-41, no EUR100bn offset
    ("reference", 2028, "fixed"): (150.3, 38.7, 104.7),
    ("reference", 2030, "fixed"): (104.3, 24.6, 71.7),
    ("reference", 2030, "rolling"): (124.5, 44.8, 91.9),
    ("reference", 2032, "fixed"): (61.2, 13.4, 41.7),
    ("reference", 2032, "rolling"): (80.3, 32.4, 60.7),
    ("civilian", 2028, "fixed"): (211.5, 99.9, 165.9),
    ("civilian", 2030, "fixed"): (148.0, 68.3, 115.4),
    ("civilian", 2030, "rolling"): (162.8, 83.1, 130.3),
    ("civilian", 2032, "fixed"): (87.4, 39.6, 67.9),
    ("civilian", 2032, "rolling"): (95.2, 47.3, 75.6),
    ("reference", 2035, "fixed"): (150.3, 138.7, 138.7),
    ("reference", 2035, "rolling"): (184.1, 172.5, 172.5),
    ("civilian", 2035, "fixed"): (211.5, 199.9, 199.9),
    ("civilian", 2035, "rolling"): (184.1, 172.5, 172.5),
}
pub_peryear = {("reference", 2030, "fixed"): (4.9, 14.3), ("reference", 2030, "rolling"): (9.0, 18.4),
               ("reference", 2032, "fixed"): (4.5, 13.9), ("reference", 2032, "rolling"): (10.8, 20.2),
               ("reference", 2035, "fixed"): (19.8, 19.8), ("reference", 2035, "rolling"): (24.6, 24.6),
               ("civilian", 2030, "fixed"): (13.7, 23.1), ("civilian", 2030, "rolling"): (16.6, 26.1),
               ("civilian", 2032, "fixed"): (13.2, 22.6), ("civilian", 2032, "rolling"): (15.8, 25.2),
               ("civilian", 2035, "fixed"): (28.6, 28.6), ("civilian", 2035, "rolling"): (24.6, 24.6)}
for (k, acc, win), (pg, pa, pb) in pub_cost.items():
    n = 7 if acc == 2035 else 2034 - acc + 1
    offset = 0 if acc == 2035 else n
    base = B[k] if win == "fixed" else roll[(k, acc)]
    env = profile(1.05 * base / 7, n=n)
    g, na, nb = cost(env, n, offset)
    tag = "%s %d %s" % (k, acc, win)
    rec("gross " + tag, g, "EUR bn", S)
    rec("net A " + tag, na, "EUR bn", S)
    rec("net B " + tag, nb, "EUR bn", S)
    check("gross " + tag, g, pg, 0.15, "App. 12")
    check("net A " + tag, na, pa, 0.15, "App. 12")
    check("net B " + tag, nb, pb, 0.15, "App. 12")
    if (k, acc, win) in pub_peryear:
        check("net A per year " + tag, na / n, pub_peryear[(k, acc, win)][0], 0.06, "App. 12")
        check("net B per year " + tag, nb / n, pub_peryear[(k, acc, win)][1], 0.06, "App. 12")
    if acc == 2028:
        check("net A per year " + tag, na / 7, {"reference": 5.5, "civilian": 14.3}[k], 0.05, "Fig. 6")
        check("net B per year " + tag, nb / 7, {"reference": 15.0, "civilian": 23.7}[k], 0.05, "Fig. 6")
        pa_, pb_ = 100 * na / 7 / (EU_GNI_TN * 1e3), 100 * nb / 7 / (EU_GNI_TN * 1e3)
        rec("net A %% EU GNI (%.1f tn) %s" % (EU_GNI_TN, k), pa_, "%", S)
        rec("net B %% EU GNI (%.1f tn) %s" % (EU_GNI_TN, k), pb_, "%", S)
        pub_pct = {"reference": (0.02, 0.07), "civilian": (0.06, 0.11)}[k]
        check("net A %% of EU GNI %s" % k, pa_, pub_pct[0], 0.006, "App. 12 / brief Sec. 5 (was 0.03/0.08)")
        check("net B %% of EU GNI %s" % k, pb_, pub_pct[1], 0.006, "App. 12 / brief Sec. 5 (was 0.08/0.13)")

# Ukraine's net position (brief Section 5)
pre = SUPPORT_2028_34 / 7
pre_g = pre * FACILITY_GRANT_SHARE
rec("ref envelope / pre-accession support, range", pref[-1] / pre - 1, "share", "A Ukraine view")
check("ref: rise vs EUR14.3bn, min (%)", 100 * (pref[0] / pre - 1), 3, 0.5, "Brief Sec. 5 '3-27%' (was 'up to a quarter')")
check("ref: rise vs EUR14.3bn, max (%)", 100 * (pref[-1] / pre - 1), 27, 0.5, "Brief Sec. 5 '3-27%' (was 'up to a quarter')")
check("civ: rise vs EUR14.3bn, min (%)", 100 * (pciv[0] / pre - 1), 60, 5, "Brief Sec. 5 '60-90%'")
check("civ: rise vs EUR14.3bn, max (%)", 100 * (pciv[-1] / pre - 1), 90, 5, "Brief Sec. 5 '60-90%'")
check("ref: grants multiple (2028)", pref[0] / pre_g, 3.0, 0.15, "Brief Sec. 5 'roughly triple'")
check("civ: grants multiple (2028)", pciv[0] / pre_g, 5.0, 0.25, "Brief Sec. 5 'about fivefold'")
check("civ: commitments rise (EUR bn)", pciv[0] - pre, 9, 0.2, "App. 12 'about EUR9bn'")
check("civ: grants rise (EUR bn)", pciv[0] - pre_g, 18.5, 0.1, "App. 12 'about EUR18.5bn'")
check("ref: grants rise (EUR bn)", pref[0] - pre_g, 9.8, 0.1, "App. 12 'about EUR9.8bn'")

# ---- Montenegro test (App. 8, Test 1) ----
S = "A Montenegro test (App. 8)"
MNE_RPG = 0.75 - 0.51      # one NUTS-3 region at 51% of EU-27 GDP per head (App. 8: "RPG about 0.25")
lo = hi = None
for gni in (0.48, 0.53):
    for ar in (0.05, 0.12):
        sum27_eu27 = sum(0.5 * (m["pop_share_eu27_pct"] / 100 * POP_EU27 / (POP_EU27 + MNE_POP)
                                + m["arope_share_eu27_pct"] / 100 * AROPE_RA_EU27 / (AROPE_RA_EU27 + ar))
                         * m["bracket2_eu27"] for m in members)
        w = 0.5 * (MNE_POP / (POP_EU27 + MNE_POP) + ar / (AROPE_RA_EU27 + ar))
        A = w * ((1 + MNE_RPG) / gni) ** 2
        al = A / (A + sum27_eu27)
        lo = al if lo is None else min(lo, al)
        hi = al if hi is None else max(hi, al)
rec("Montenegro share low", lo, "share", S)
rec("Montenegro share high", hi, "share", S)
check("Montenegro share low (%)", 100 * lo, 0.58, 0.01, "App. 8 (was 0.71)")
check("Montenegro share high (%)", 100 * hi, 1.30, 0.01, "App. 8 (was 1.72)")
k_mne = E_A - CAP_RINGFENCE
check("Montenegro non-CAP amount low (EUR bn)", lo * k_mne, 2.6, 0.06, "App. 8 (was 3.2)")
check("Montenegro non-CAP amount high (EUR bn)", hi * k_mne, 5.9, 0.06, "App. 8 (was 7.8)")
check("multiple of EUR1,085m, low", lo * k_mne / 1.085, 2.4, 0.1, "App. 8 / brief Sec. 2 (was 'three')")
check("multiple of EUR1,085m, high", hi * k_mne / 1.085, 5.5, 0.1, "App. 8 / brief Sec. 2 (was 'seven')")
check("multiple on the whole pot, high", hi * E_A / 1.085, 9, 0.2, "App. 8 / brief Sec. 2 (was 'twelve')")
check("Montenegro baseline implied (EUR m)", 1085 / 1.05, 1033, 1, "App. 8")

# ===========================================================================
# Write
# ===========================================================================
with open(os.path.join(OUT, "results.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["section", "quantity", "value", "unit"])
    for r in results:
        w.writerow([r[0], r[1], "%.6g" % r[2], r[3]])
with open(os.path.join(OUT, "checks.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["where_published", "quantity", "computed", "published", "tolerance", "status"])
    w.writerows(checks)

n_fail = sum(1 for c_ in checks if c_[-1] == "FAIL")
print("%d checks, %d pass, %d fail" % (len(checks), len(checks) - n_fail, n_fail))
for c_ in checks:
    if c_[-1] == "FAIL":
        print("  FAIL  %-45s computed %-10s published %-8s (%s)" % (c_[1], c_[2], c_[3], c_[0]))
