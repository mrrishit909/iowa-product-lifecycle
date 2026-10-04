"""Step 5: the project's check. Recompute with different code, in plain Python (csv, zipfile, math and loops: no pandas, numpy or DuckDB), and compare with results/:

    ./venv/bin/python check.py        (about 3 minutes)

1. Spot recount of the aggregation: 2012 and 2025 are read again from the raw zips, repeated rows removed, and every item-month row of those years
   (dollars, bottles, lines, distinct stores) and the year's line of year_audit.csv is compared with data/agg/item_month.csv.
2. Everything in results/ from the item-month file: the audit, the monthly series (active, alive and trailing-12 items, introductions, discontinuations),
   the Kaplan-Meier tables (every survival, Greenwood error and median, overall and by group, and the gap-rule sensitivity), the yearly table (introductions,
   discontinuations, young-item revenue, Pareto shares, Gini), the year-to-year stability of the top items, the ramp statistics and curves, the silent-run
   tables (gap rules, run lengths, share silent by number of stores) and the relabel counts. Dense arrays and run-length scans here, dictionaries and sets there.
Comparisons are at a relative tolerance of 1e-8 (1e-9 for sums), counts exact.
"""
import csv
import math
import os
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
D, R = HERE / "data", HERE / "results"
NM = 168
n_ok = 0


def same(label, got, want, rel=1e-8, absol=1e-9):
    global n_ok
    n_ok += 1
    want = float(want)
    assert abs(got - want) <= rel * abs(want) + absol, f"{label}: recount {got} != results {want}"


def exact(label, got, want):
    global n_ok
    n_ok += 1
    assert str(got) == str(want), f"{label}: recount {got} != results {want}"


def table(name):
    return list(csv.DictReader(open(R / name)))


def month_index(s):
    return (int(s[:4]) - 2012) * 12 + int(s[5:7]) - 1


# ---------------------------------------------------------------- 1. raw recount
def recount_year(y):
    z = zipfile.ZipFile(D / "raw" / f"liquor_{y}.zip")
    want = ("invoice_id", "ordered_on", "store_no", "store_city", "county_name", "item_no", "im_desc", "category_name", "bottle_volume_ml", "pack", "sales_bottles", "sales_dollars")
    seen = set()
    raw = 0
    cell = {}
    for name in sorted(z.namelist()):
        with z.open(name) as f:
            rd = csv.reader((ln.decode("utf-8") for ln in f))
            head = next(rd)
            ix = [head.index(c) for c in want]
            for r in rd:
                raw += 1
                v = [r[i] for i in ix]
                k = hash("\x1f".join(v))
                if k in seen:
                    continue
                seen.add(k)
                try:
                    bt = float(v[10])
                except ValueError:
                    bt = 0.0
                try:
                    dl = float(v[11])
                except ValueError:
                    dl = 0.0
                key = (v[5].strip(), v[1][:7])
                e = cell.setdefault(key, [0.0, 0.0, 0, set()])
                e[0] += dl; e[1] += bt; e[2] += 1; e[3].add(v[2].strip())
    return raw, len(seen), cell


def check_aggregation(im_rows, ya):
    for y in (2012, 2025):
        raw, lines, cell = recount_year(y)
        a = next(r for r in ya if int(r["year"]) == y)
        same(f"{y} raw", raw, a["raw_lines"]); same(f"{y} lines", lines, a["lines"])
        file_cells = {k: v for k, v in im_rows.items() if k[1].startswith(str(y))}
        assert set(file_cells) == set(cell), f"{y}: item-month keys differ"
        for k, e in cell.items():
            r = file_cells[k]
            same("im dollars", e[0], r["dollars"], 1e-9, 1e-6); same("im bottles", e[1], r["bottles"]); same("im lines", e[2], r["lines"]); same("im stores", len(e[3]), r["stores"])


# ---------------------------------------------------------------- helpers
def km_table(pairs, times=(12, 24, 36, 60, 84, 120)):
    """pairs: list of (duration, event). Returns (S, se, at_risk_after) at the times 12..120 and the median."""
    pairs = sorted(pairs)
    N = len(pairs)
    S, gw, pos, out, median = 1.0, 0.0, 0, {}, None
    ti = 0
    while pos < N:
        t = pairs[pos][0]
        while ti < len(times) and times[ti] < t:  # report the survival just before this time
            out[times[ti]] = (S, S * math.sqrt(gw), sum(1 for p in pairs if p[0] > times[ti])); ti += 1
        j = pos
        d = 0
        while j < N and pairs[j][0] == t:
            d += pairs[j][1]
            j += 1
        at_risk = N - pos
        if d:
            S *= (at_risk - d) / at_risk
            if at_risk > d:
                gw += d / (at_risk * (at_risk - d))
            if median is None and S <= 0.5:
                median = t
        pos = j
    while ti < len(times):
        out[times[ti]] = (S, S * math.sqrt(gw), sum(1 for p in pairs if p[0] > times[ti])); ti += 1
    return out, median


def avg_ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    a = 0
    while a < len(order):
        b = a
        while b < len(order) - 1 and v[order[b + 1]] == v[order[a]]:
            b += 1
        for c in range(a, b + 1):
            r[order[c]] = (a + b + 2) / 2
        a = b + 1
    return r


def pearson(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return sxy / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))


def med(v):
    v = sorted(v)
    n = len(v)
    return v[(n - 1) // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def qnt(v, q):
    v = sorted(v)
    return v[int(q * (len(v) - 1))]


FAM = [("whiskey", ("WHISK", "BOURBON", "SCOTCH", "RYE")), ("vodka", ("VODKA",)), ("rum", ("RUM",)), ("tequila", ("TEQUILA", "MEZCAL")), ("gin", ("GIN",)),
       ("brandy", ("BRANDY", "COGNAC")), ("liqueur", ("LIQUEUR", "SCHNAPPS", "CORDIAL", "AMARETTO", "CREME", "TRIPLE SEC", "ANISETTE", "CURACAO", "ROCK & RYE")), ("cocktail", ("COCKTAIL", "MARGARITA"))]


def fam_of(cat):
    u = cat.upper()
    for n, ks in FAM:
        for k in ks:
            if k in u:
                return n
    return "other"


def main():
    im_rows = {(r["item_no"], r["month"]): r for r in csv.DictReader(open(D / "agg" / "item_month.csv"))}
    ya = list(csv.DictReader(open(D / "agg" / "year_audit.csv")))
    if not os.environ.get("CHECK_FAST"):  # CHECK_FAST=1 skips step 1 (about 2 minutes) while developing
        check_aggregation(im_rows, ya)
    items = sorted({k[0] for k in im_rows})
    dol = {i: [0.0] * NM for i in items}
    sto = {i: [0] * NM for i in items}
    present = {i: [False] * NM for i in items}
    for (i, m), r in im_rows.items():
        k = month_index(m)
        dol[i][k] = float(r["dollars"]); sto[i][k] = int(r["stores"]); present[i][k] = True
    info = {r["item_no"]: r for r in csv.DictReader(open(D / "agg" / "item_info.csv"))}
    act = {i: [m for m in range(NM) if dol[i][m] > 0] for i in items}
    live = [i for i in items if act[i]]
    first = {i: act[i][0] for i in live}
    last = {i: act[i][-1] for i in live}
    new = [i for i in live if first[i] >= 12]
    disc = {i: last[i] + 12 <= NM - 1 for i in live}
    # ---- audit
    A = {r["check"]: r["value"] for r in table("audit.csv")}
    exact("item-months", len(im_rows), A["item-months in the file"]); exact("items", len(items), A["items"]); exact("never", len(items) - len(live), A["items with no month of positive dollars (dropped)"])
    exact("jan 2012", sum(1 for i in live if first[i] == 0), A["items active in January 2012 (introduction before the data)"]); exact("2012", sum(1 for i in live if 0 < first[i] < 12), A["items first sold in 2012 after January (introduction unknown)"])
    exact("new", len(new), A["new items (first sale in 2013 or later)"]); exact("disc", sum(disc[i] for i in new), A["new items discontinued (12 silent months after the last sale)"]); exact("cens", sum(not disc[i] for i in new), A["new items still on sale or censored"])
    exact("nondigit", sum(1 for i in items if not i.isdigit()), A["item numbers that are not digits"]); exact("one month", sum(1 for i in new if len(act[i]) == 1), A["items sold in one month only (new items)"])
    exact("gaps", sum(1 for i in live if last[i] - first[i] + 1 != len(act[i])), A["items with a silent month between first and last sale"])
    exact("raw lines", sum(int(r["raw_lines"]) for r in ya), A["raw lines in the files, 2012-2025"]); exact("lines", sum(int(r["lines"]) for r in ya), A["lines left after removing repeated whole rows"])
    # ---- monthly
    stores_active = [set() for _ in range(NM)]
    for r in csv.DictReader(open(D / "agg" / "store_month.csv")):
        if float(r["dollars"]) > 0:
            stores_active[month_index(r["month"])].add(r["store_no"])
    active = [0] * NM; alive = [0] * (NM + 1); t12 = [0] * NM; intro = [0] * NM; disc_n = [0] * NM; dsum = [0.0] * NM
    for i in live:
        for m in act[i]:
            active[m] += 1
        alive[first[i]] += 1; alive[last[i] + 1] -= 1
        until = -1
        for m in act[i]:
            for k in range(max(m, until + 1), min(m + 11, NM - 1) + 1):
                t12[k] += 1
            until = max(until, m + 11)
        if first[i] >= 12:
            intro[first[i]] += 1
        if disc[i]:
            disc_n[last[i]] += 1
    for i in items:
        for m in range(NM):
            dsum[m] += dol[i][m]
    run = 0
    for r in table("monthly.csv"):
        m = month_index(r["month"]); run += alive[m]
        exact("active", active[m], r["active_items"]); exact("alive", run, r["alive_items"])
        if m >= 11:
            exact("t12", t12[m], r["sold_in_last_12"])
        else:
            assert r["sold_in_last_12"] == ""
        exact("intro", intro[m], r["introductions"])
        if m <= NM - 13:
            exact("disc", disc_n[m], r["discontinuations"])
        else:
            assert r["discontinuations"] == ""
        exact("stores", len(stores_active[m]), r["active_stores"]); same("dollars", dsum[m], r["dollars"], 1e-9, 0.01)
    # ---- survival
    def lifetime(i, g=12):
        return (last[i] - first[i] + 1, 1) if last[i] + g <= NM - 1 else (NM - first[i], 0)
    fams = {}
    for i in new:
        fams[i] = fam_of(info[i]["category"]) if i in info else "other"
    count = {}
    for i in new:
        count[fams[i]] = count.get(fams[i], 0) + 1
    topf = sorted((f for f in count if f != "other"), key=lambda f: (-count[f], f))[:5]
    groups = {"all new items": new, "introduced 2013-2016": [i for i in new if 12 <= first[i] <= 59], "introduced 2017-2020": [i for i in new if 60 <= first[i] <= 107], "introduced 2021-2025": [i for i in new if first[i] >= 108]}
    for f in topf:
        groups["family " + f] = [i for i in new if fams[i] == f]
    for nme, lo, hi in (("1-2 stores", 1, 2), ("3-17 stores", 3, 17), ("18+ stores", 18, 10 ** 9)):
        groups["launch " + nme] = [i for i in new if lo <= sto[i][first[i]] <= hi]
    curves_cache = {}
    kms = {g: km_table([lifetime(i) for i in its]) for g, its in groups.items()}
    for r in table("km.csv"):
        out = kms[r["group"]][0][int(r["month"])]
        same("km s", out[0], r["survival"]); same("km se", out[1], r["greenwood_se"], 1e-8, 1e-12); exact("km at risk", out[2], r["still_under_observation"])
    for r in table("km_curve.csv"):
        if r["group"] not in curves_cache:
            curves_cache[r["group"]] = km_table([lifetime(i) for i in groups[r["group"]]], tuple(range(1, 121)))[0]
        same("km curve", curves_cache[r["group"]][int(r["month"])][0], r["survival"]); exact("km curve at risk", curves_cache[r["group"]][int(r["month"])][2], r["still_under_observation"])
    for r in table("km_groups.csv"):
        its = groups[r["group"]]; out, md = kms[r["group"]]
        exact("n", len(its), r["items"]); exact("events", sum(lifetime(i)[1] for i in its), r["discontinued"]); exact("cens", sum(1 - lifetime(i)[1] for i in its), r["censored"])
        for t, k in ((12, "s12"), (36, "s36"), (60, "s60")):
            same(k, out[t][0], r[k])
        exact("median", md if md is not None else "", r["median_months"])
    for r in table("km_sensitivity.csv"):
        g = int(r["gap_rule_months"]); out, md = km_table([lifetime(i, g) for i in new])
        exact("events g", sum(lifetime(i, g)[1] for i in new), r["events"])
        for t, k in ((12, "s12"), (36, "s36"), (60, "s60")):
            same(k, out[t][0], r[k])
        exact("median g", md if md is not None else "", r["median_months"])
    S = {r["key"]: r["value"] for r in table("summary.csv")}
    dl = [last[i] - first[i] + 1 for i in new if disc[i]]
    same("median life", med(dl), S["median lifetime of discontinued new items, months"]); same("mean life", sum(dl) / len(dl), S["mean lifetime of discontinued new items, months"]); exact("new", len(new), S["new items"])
    # ---- yearly and Pareto
    yearly = {int(r["year"]): r for r in table("yearly.csv")}
    revs, tops = {}, {}
    for y in range(2012, 2026):
        lo = (y - 2012) * 12
        rev = {}
        for i in items:
            if any(present[i][m] for m in range(lo, lo + 12)):
                rev[i] = sum(dol[i][m] for m in range(lo, lo + 12))
        pos = {i: v for i, v in rev.items() if v > 0}
        revs[y] = pos
        order = sorted(pos, key=lambda i: (-round(pos[i], 2), i))
        n, tot = len(order), sum(pos.values())
        r = yearly[y]
        exact("active", sum(1 for i in live if any(dol[i][m] > 0 for m in range(lo, lo + 12))), r["active_items"])
        if y >= 2013:
            exact("intro", sum(1 for i in new if lo <= first[i] < lo + 12), r["introductions"])
        else:
            assert r["introductions"] == ""
        if y <= 2024:
            exact("disc", sum(1 for i in live if disc[i] and lo <= last[i] < lo + 12), r["discontinuations"])
        else:
            assert r["discontinuations"] == ""
        dec = sum(1 for i in live if dol[i][lo + 11] > 0)
        exact("december", dec, r["december_active"])
        same("dollars", sum(dol[i][m] for i in items for m in range(lo, lo + 12)), r["dollars"], 1e-9, 0.01)
        if y >= 2014:
            same("young", sum(dol[i][m] for i in new for m in range(lo, lo + 12) if m - first[i] < 24) / sum(dol[i][m] for i in items for m in range(lo, lo + 12)), r["young_share"], 1e-9)
            same("young items", sum(1 for i in new if dol[i][lo + 11] > 0 and lo + 11 - first[i] < 24) / dec, r["young_share_of_december_items"], 1e-9)
        exact("ranked", n, r["ranked_items"]); exact("not positive", len(rev) - n, r["items_not_positive"])
        cum, k80 = 0.0, 0
        for k in range(n):
            cum += pos[order[k]]
            if 5 * cum >= 4 * tot:
                k80 = k + 1
                break
        for key, num, den in (("top1pct_share", 1, 100), ("top10pct_share", 1, 10), ("top20pct_share", 1, 5)):
            kk = -(-n * num // den)
            same(key, sum(pos[i] for i in order[:kk]) / tot, r[key], 1e-9)
        exact("k80", k80, r["items_for_80pct"]); same("k80 share", k80 / n, r["items_for_80pct_share"], 1e-9)
        asc = sorted(pos.values())
        same("gini", 2 * sum((j + 1) * v for j, v in enumerate(asc)) / (n * tot) - (n + 1) / n, r["gini"], 1e-9)
        tops[y] = (order[:100], set(order[:k80]))
    for r in table("pareto_stability.csv"):
        y = int(r["year"]); both = [i for i in revs[y] if i in revs[y + 1]]
        same("top100", len(set(tops[y][0]) & set(tops[y + 1][0])) / 100, r["top100_kept"]); same("a80 kept", len(tops[y][1] & tops[y + 1][1]) / len(tops[y][1]), r["a80_kept"])
        same("a80 share", sum(revs[y + 1][i] for i in tops[y][1] if i in revs[y + 1]) / sum(revs[y + 1].values()), r["next_year_share_of_a80"], 1e-9)
        same("spearman", pearson(avg_ranks([revs[y][i] for i in both]), avg_ranks([revs[y + 1][i] for i in both])), r["spearman"], 1e-9); exact("both", len(both), r["items_in_both"])
    # ---- ramp
    study = [i for i in new if first[i] <= 132 and last[i] - first[i] + 1 >= 12]
    halfs, peaks, curves, scs, lasting = [], [], [], [], []
    for i in study:
        d = [max(dol[i][first[i] + k], 0.0) if first[i] + k < NM else 0.0 for k in range(36)]
        tr = []
        for k in range(36):
            w = d[max(0, k - 2):k + 1]
            tr.append(sum(w) / len(w))
        pk = max(tr)
        if pk <= 0:
            continue
        k = 0
        while tr[k] < 0.5 * pk:
            k += 1
        halfs.append(k); peaks.append(tr.index(pk)); curves.append([v / pk for v in tr]); scs.append([sto[i][first[i] + k] if first[i] + k < NM else 0 for k in range(36)])
        lasting.append(last[i] - first[i] + 1 >= 24)
    n = len(halfs); slow = [h for h in halfs if h > 0]
    RM = {r["key"]: r["value"] for r in table("ramp.csv")}
    exact("ramp n", n, RM["items in the ramp study"]); exact("started", sum(1 for i in new if first[i] <= 132), RM["new items started by 2023-01"])
    same("launch half", sum(h == 0 for h in halfs) / n, RM["share reaching half of their peak in the launch month"]); same("within 3", sum(h <= 2 for h in halfs) / n, RM["share reaching half within 3 months (months 0 to 2)"])
    same("median half", med(halfs), RM["median months to half of peak"]); same("q1", qnt(halfs, 0.25), RM["quartile 1"]); same("q3", qnt(halfs, 0.75), RM["quartile 3"])
    same("peak 12", sum(p < 12 for p in peaks) / n, RM["share whose peak is within the first 12 months"]); same("peak 24", sum(p >= 24 for p in peaks) / n, RM["share whose peak is in months 24 to 35"])
    exact("slow n", len(slow), RM["slow starters (not at half of their peak in the launch month)"]); same("slow median", med(slow), RM["median months to half of peak, slow starters"])
    same("slow q1", qnt(slow, 0.25), RM["slow starters quartile 1"]); same("slow q3", qnt(slow, 0.75), RM["slow starters quartile 3"]); same("slow 6", sum(h <= 6 for h in slow) / len(slow), RM["share of slow starters reaching half within 6 months"])
    for r in table("ramp_half.csv"):
        lab = r["months_to_half_of_peak"]
        lo, hi = (int(lab), int(lab)) if lab.isdigit() else tuple(int(x) for x in lab.split("-"))
        exact("half bin " + lab, sum(1 for h in halfs if lo <= h <= hi), r["items"]); same("half share " + lab, sum(1 for h in halfs if lo <= h <= hi) / n, r["share"], 1e-9)
    lc = [c for c, l in zip(curves, lasting) if l]
    exact("lasting", len(lc), RM["items in the ramp study that lasted 24 months or more"])
    for r in table("ramp_curve.csv"):
        k = int(r["month_since_launch"])
        same("curve", med([c[k] for c in curves]), r["median_share_of_peak"], 1e-9); same("curve stores", med([s[k] for s in scs]), r["median_stores"]); same("curve lasting", med([c[k] for c in lc]), r["median_share_of_peak_lasting_24"], 1e-9)
    # ---- silent runs
    internal, terminal = [], []
    for i in live:
        flag = [d > 0 for d in dol[i]]
        m = first[i]
        while m <= last[i]:
            if not flag[m]:
                s = m
                while not flag[m]:
                    m += 1
                internal.append(m - s)
            else:
                m += 1
        if last[i] < NM - 1:
            terminal.append(NM - 1 - last[i])
    for r in table("gap_rules.csv"):
        g = int(r["gap_rule_months"]); a = sum(1 for L in internal if L >= g); b = sum(1 for L in terminal if L >= g)
        exact("internal", a, r["internal_runs_that_return"]); exact("terminal", b, r["terminal_runs"]); same("false share", a / (a + b), r["false_share"], 1e-9)
    for r in table("gap_lengths.csv"):
        lab = r["length"]
        lo, hi = (int(lab), int(lab)) if lab.isdigit() else (24, 10 ** 9) if lab == "24+" else tuple(int(x) for x in lab.split("-"))
        exact("run len " + lab, sum(1 for L in internal if lo <= L <= hi), r["runs"])
    for r in table("silent_by_stores.csv"):
        lab = r["stores_buying_that_month"]
        lo, hi = (1, 1) if lab == "1 store" else (100, 10 ** 9) if lab == "100+ stores" else tuple(int(x) for x in lab.split(" ")[0].split("-"))
        tot = sil = 0
        for i in live:
            for m in act[i]:
                if m < last[i] and lo <= sto[i][m] <= hi:
                    tot += 1
                    sil += dol[i][m + 1] <= 0
        exact("band items", tot, r["item_months"]); exact("band silent", sil, r["next_month_silent"]); same("band share", sil / tot, r["share_silent"], 1e-9)
    # ---- relabels
    by = {}
    for i in live:
        if i in info:
            by.setdefault(info[i]["description"].strip().upper(), []).append(i)
    pred = {}
    for i in new:
        if i in info:
            pred[i] = any(j != i and disc[j] and abs(first[i] - last[j]) <= 6 for j in by[info[i]["description"].strip().upper()])
    for r in table("relabels.csv"):
        y = int(r["year"]); its = [i for i in pred if 12 * (y - 2012) <= first[i] < 12 * (y - 2012) + 12]
        exact("relabel n", len(its), r["new_items"]); exact("relabel k", sum(pred[i] for i in its), r["with_predecessor_of_same_description"])
    ys = [i for i in pred if first[i] <= 155]
    exact("relabel total", sum(pred[i] for i in ys), S["new items 2013-2024 with a same-description predecessor"]); exact("relabel matched", len(ys), S["new items 2013-2024 matched"])
    print(f"check.py: {n_ok} recomputed numbers agree with results/ (raw spot recount of 2012 and 2025, every lifecycle number rebuilt in plain Python)")


if __name__ == "__main__":
    main()
