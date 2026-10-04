"""Steps 3-4: audit and product-lifecycle analysis of the Iowa liquor items.   ./venv/bin/python analyze.py   (about a minute)

Input: data/agg/item_month.csv (per item and month: dollars, bottles, lines, number of distinct stores that bought it), item_info.csv (the
latest description and category of each item), store_month.csv, year_audit.csv; all built by aggregate.py from the 2012-2025 files.
Definitions (months are counted 0 = January 2012 to 167 = December 2025):
  active          an item is active in a month if its dollars that month are > 0.
  first, last     the first and last active month of an item.
  new item        first >= 12 (no sale in the 12 months before: the files start in January 2012, so earlier items have unknown introduction dates).
  discontinued    last <= 155 (no sale in the 12 months that follow, all of them observed); an item whose last sale is later is right-censored.
  lifetime        last - first + 1 months for a discontinued item; 168 - first (months to the end of the data) for a censored one.
  survival        Kaplan-Meier on the new items (computed here by hand), with Greenwood standard errors; sensitivity to a gap rule of 6 and 24 months.
  young revenue   dollars of new items in the first 24 months after their first sale / all dollars; defined from 2014.
  Pareto          items ranked by their dollars in a year (items with positive net dollars); share of the top 1/10/20 percent, items needed for 80
                  percent, Gini; stability between consecutive years.
  ramp            for new items that started by January 2023 (36 months observable) and lasted 12 months or more: trailing 3-month mean of monthly
                  dollars, months from launch to the first time it reaches half of its maximum over the first 36 months.
  gaps            a silent run is a stretch of months without sale between first and last (internal) or after last (terminal). A gap rule of G months
                  declares an item discontinued after G silent months; the rule's false share is internal runs >= G over (internal + terminal runs >= G).
"""
import csv, math, os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
AGG, R = os.path.join(HERE, "data", "agg"), os.path.join(HERE, "results")
NM, G, NEWFROM, YOUNG = 168, 12, 12, 24
KM_T = (12, 24, 36, 60, 84, 120)
FAMILIES = [("whiskey", ("WHISK", "BOURBON", "SCOTCH", "RYE")), ("vodka", ("VODKA",)), ("rum", ("RUM",)), ("tequila", ("TEQUILA", "MEZCAL")), ("gin", ("GIN",)),
            ("brandy", ("BRANDY", "COGNAC")), ("liqueur", ("LIQUEUR", "SCHNAPPS", "CORDIAL", "AMARETTO", "CREME", "TRIPLE SEC", "ANISETTE", "CURACAO", "ROCK & RYE")), ("cocktail", ("COCKTAIL", "MARGARITA"))]
LAUNCH = [("1-2 stores", 1, 2), ("3-17 stores", 3, 17), ("18+ stores", 18, 10 ** 9)]
BANDS = [("1 store", 1, 1), ("2-4 stores", 2, 4), ("5-19 stores", 5, 19), ("20-99 stores", 20, 99), ("100+ stores", 100, 10 ** 9)]
HALF_START_MAX = 132


def family(cat):
    c = cat.upper()
    for name, keys in FAMILIES:
        if any(k in c for k in keys):
            return name
    return "other"


def mi(month):
    return (int(month[:4]) - 2012) * 12 + int(month[5:7]) - 1


def label(m):
    return f"{2012 + m // 12}-{m % 12 + 1:02d}"


def km(durs, events, times):
    """Kaplan-Meier survival and Greenwood standard error at the given times, and the median (first time S <= 0.5)."""
    order = sorted(set(d for d, e in zip(durs, events) if e))
    s, gw, out, med, k = 1.0, 0.0, {}, None, 0
    for t in times:
        while k < len(order) and order[k] <= t:
            tt = order[k]
            n = sum(1 for d in durs if d >= tt)
            d_ = sum(1 for d, e in zip(durs, events) if e and d == tt)
            s *= 1 - d_ / n
            gw += d_ / (n * (n - d_)) if n > d_ else 0.0
            if med is None and s <= 0.5:
                med = tt
            k += 1
        out[t] = (s, s * math.sqrt(gw), sum(1 for d in durs if d > t))
    while med is None and k < len(order):
        tt = order[k]
        n = sum(1 for d in durs if d >= tt)
        d_ = sum(1 for d, e in zip(durs, events) if e and d == tt)
        s *= 1 - d_ / n
        if s <= 0.5:
            med = tt
        k += 1
    return out, med


def median(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def quantile(v, q):
    v = sorted(v)
    return v[int(q * (len(v) - 1))]


def ranks(vals):
    """Average ranks (1-based) with ties averaged."""
    idx = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0.0] * len(vals)
    i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and vals[idx[j + 1]] == vals[idx[i]]:
            j += 1
        for t in range(i, j + 1):
            r[idx[t]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    return sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))


def write(name, header, rows):
    with open(os.path.join(R, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    os.makedirs(R, exist_ok=True)
    dollars = defaultdict(dict)   # item -> {month: dollars}
    stores = defaultdict(dict)    # item -> {month: stores}
    nrows = 0
    for r in csv.DictReader(open(os.path.join(AGG, "item_month.csv"))):
        m = mi(r["month"])
        dollars[r["item_no"]][m] = float(r["dollars"])
        stores[r["item_no"]][m] = int(r["stores"])
        nrows += 1
    info = {r["item_no"]: r for r in csv.DictReader(open(os.path.join(AGG, "item_info.csv")))}
    ya = list(csv.DictReader(open(os.path.join(AGG, "year_audit.csv"))))
    act = {i: sorted(m for m, d in dm.items() if d > 0) for i, dm in dollars.items()}
    never = [i for i, a in act.items() if not a]
    act = {i: a for i, a in act.items() if a}
    first = {i: a[0] for i, a in act.items()}
    last = {i: a[-1] for i, a in act.items()}
    new = sorted(i for i in act if first[i] >= NEWFROM)
    disc = {i: last[i] <= NM - 1 - G for i in act}
    audit = [("item-months in the file", nrows), ("items", len(dollars)), ("items with no month of positive dollars (dropped)", len(never)),
             ("items active in January 2012 (introduction before the data)", sum(1 for i in act if first[i] == 0)),
             ("items first sold in 2012 after January (introduction unknown)", sum(1 for i in act if 1 <= first[i] < NEWFROM)),
             ("new items (first sale in 2013 or later)", len(new)), ("new items discontinued (12 silent months after the last sale)", sum(disc[i] for i in new)),
             ("new items still on sale or censored", sum(1 for i in new if not disc[i])), ("item numbers that are not digits", sum(1 for i in dollars if not i.isdigit())),
             ("items sold in one month only (new items)", sum(1 for i in new if len(act[i]) == 1)),
             ("items with a silent month between first and last sale", sum(1 for i in act if last[i] - first[i] + 1 > len(act[i]))),
             ("raw lines in the files, 2012-2025", sum(int(r["raw_lines"]) for r in ya)), ("lines left after removing repeated whole rows", sum(int(r["lines"]) for r in ya))]
    write("audit.csv", ["check", "value"], audit)

    # ---- monthly
    sm = defaultdict(set)
    for r in csv.DictReader(open(os.path.join(AGG, "store_month.csv"))):
        if float(r["dollars"]) > 0:
            sm[mi(r["month"])].add(r["store_no"])
    mrev = [0.0] * NM
    for i, dm in dollars.items():
        for m, d in dm.items():
            mrev[m] += d
    rows = []
    for m in range(NM):
        active = sum(1 for i in act if m in dollars[i] and dollars[i][m] > 0)
        alive = sum(1 for i in act if first[i] <= m <= last[i])
        t12 = sum(1 for i in act if any(dollars[i].get(k, 0) > 0 for k in range(max(0, m - 11), m + 1))) if m >= 11 else ""
        rows.append([label(m), active, alive, t12, sum(1 for i in new if first[i] == m), sum(1 for i in act if last[i] == m and disc[i]) if m <= NM - 1 - G else "", len(sm[m]), round(mrev[m], 2)])
    write("monthly.csv", ["month", "active_items", "alive_items", "sold_in_last_12", "introductions", "discontinuations", "active_stores", "dollars"], rows)

    # ---- survival
    fam = {i: family(info[i]["category"]) if i in info else "other" for i in act}
    first_stores = {i: stores[i][first[i]] for i in act}

    def life(i, g=G):
        return (last[i] - first[i] + 1, True) if last[i] <= NM - 1 - g else (NM - first[i], False)
    groups = [("all new items", new)]
    groups += [(f"introduced {label(a)[:4]}-{label(b)[:4]}", [i for i in new if a <= first[i] <= b]) for a, b in ((12, 59), (60, 107), (108, 167))]
    cnt = defaultdict(int)
    for i in new:
        cnt[fam[i]] += 1
    topf = [f for f, _ in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])) if f != "other"][:5]
    groups += [(f"family {f}", [i for i in new if fam[i] == f]) for f in topf]
    groups += [(f"launch {n}", [i for i in new if lo <= first_stores[i] <= hi]) for n, lo, hi in LAUNCH]
    krows, grows = [], []
    for name, its in groups:
        d = [life(i)[0] for i in its]
        e = [life(i)[1] for i in its]
        out, med = km(d, e, KM_T)
        for t in KM_T:
            krows.append([name, t, out[t][2], out[t][0], out[t][1]])
        grows.append([name, len(its), sum(e), len(its) - sum(e)] + [out[t][0] for t in (12, 36, 60)] + [med if med is not None else ""])
    crows = []
    for name, its in groups:
        if name.startswith(("all", "introduced", "launch")):
            d = [life(i)[0] for i in its]
            e = [life(i)[1] for i in its]
            out, _ = km(d, e, range(1, 121))
            crows += [[name, t, out[t][0], out[t][2]] for t in range(1, 121)]
    write("km_curve.csv", ["group", "month", "survival", "still_under_observation"], crows)
    write("km.csv", ["group", "month", "still_under_observation", "survival", "greenwood_se"], krows)
    write("km_groups.csv", ["group", "items", "discontinued", "censored", "s12", "s36", "s60", "median_months"], grows)
    srows = []
    for g in (6, 12, 24):
        d = [life(i, g)[0] for i in new]
        e = [life(i, g)[1] for i in new]
        out, med = km(d, e, KM_T)
        srows.append([g, sum(e), out[12][0], out[36][0], out[60][0], med if med is not None else ""])
    write("km_sensitivity.csv", ["gap_rule_months", "events", "s12", "s36", "s60", "median_months"], srows)
    # median lifetime of the discontinued only (a biased summary: shown to be contrasted with KM)
    dl = [last[i] - first[i] + 1 for i in new if disc[i]]

    # ---- yearly
    yrs = list(range(2012, 2026))
    rows, prev = [], None
    ysets, yrev = {}, {}
    for y in yrs:
        ms = range((y - 2012) * 12, (y - 2012) * 12 + 12)
        rev = {}
        for i, dm in dollars.items():
            s = sum(dm.get(m, 0.0) for m in ms)
            if any(m in dm for m in ms):
                rev[i] = s
        pos = {i: v for i, v in rev.items() if v > 0}
        yrev[y] = pos
        order = sorted(pos, key=lambda i: (-round(pos[i], 2), i))
        n = len(order)
        tot = sum(pos[i] for i in order)
        top = lambda num, den: sum(pos[i] for i in order[:(n * num + den - 1) // den]) / tot
        cum, k80 = 0.0, 0
        for k, i in enumerate(order, 1):
            cum += pos[i]
            if cum * 5 >= tot * 4:
                k80 = k
                break
        asc = sorted(pos[i] for i in order)
        gini = 2 * sum((j + 1) * v for j, v in enumerate(asc)) / (n * tot) - (n + 1) / n
        ysets[y] = (order, set(order[:k80]), set(order[:100]))
        ar = sum(1 for i in act if any(dollars[i].get(m, 0) > 0 for m in ms))
        dec = sum(1 for i in act if dollars[i].get(ms[-1], 0) > 0)
        yt = sum(sum(v for m, v in dollars[i].items() if m in ms) for i in dollars)
        young = ""
        if y >= 2014:
            young = sum(dollars[i][m] for i in new for m in ms if m in dollars[i] and m - first[i] < YOUNG) / yt
        yis = sum(1 for i in new if dollars[i].get(ms[-1], 0) > 0 and ms[-1] - first[i] < YOUNG) / dec if y >= 2014 else ""
        rows.append([y, ar, sum(1 for i in new if first[i] // 12 + 2012 == y) if y >= 2013 else "", sum(1 for i in act if disc[i] and last[i] // 12 + 2012 == y) if y <= 2024 else "", dec, round(yt, 2), young,
                     n, len(rev) - n, top(1, 100), top(1, 10), top(1, 5), k80, k80 / n, gini, yis])
    write("yearly.csv", ["year", "active_items", "introductions", "discontinuations", "december_active", "dollars", "young_share", "ranked_items", "items_not_positive", "top1pct_share",
                         "top10pct_share", "top20pct_share", "items_for_80pct", "items_for_80pct_share", "gini", "young_share_of_december_items"], rows)
    prow = []
    for y in range(2012, 2025):
        o1, a1, t1 = ysets[y]
        o2, a2, t2 = ysets[y + 1]
        both = [i for i in yrev[y] if i in yrev[y + 1]]
        tot2 = sum(yrev[y + 1].values())
        prow.append([y, y + 1, len(t1 & t2) / 100, len(a1 & a2) / len(a1), sum(yrev[y + 1][i] for i in a1 if i in yrev[y + 1]) / tot2, spearman([yrev[y][i] for i in both], [yrev[y + 1][i] for i in both]), len(both)])
    write("pareto_stability.csv", ["year", "next_year", "top100_kept", "a80_kept", "next_year_share_of_a80", "spearman", "items_in_both"], prow)

    # ---- ramp
    ramp_items = [i for i in new if first[i] <= HALF_START_MAX and last[i] - first[i] + 1 >= 12]
    half, peakk, curves, scurves, lasting = [], [], [], [], []
    for i in ramp_items:
        d = [max(dollars[i].get(first[i] + k, 0.0), 0.0) for k in range(36)]
        tr = [sum(d[max(0, k - 2):k + 1]) / len(d[max(0, k - 2):k + 1]) for k in range(36)]
        pk = max(tr)
        if pk <= 0:
            continue
        half.append(next(k for k in range(36) if tr[k] >= 0.5 * pk))
        peakk.append(tr.index(pk))
        curves.append([v / pk for v in tr])
        scurves.append([stores[i].get(first[i] + k, 0) for k in range(36)])
        lasting.append(last[i] - first[i] + 1 >= 24)
    n = len(half)
    slow = [h for h in half if h > 0]
    lc = [c for c, l in zip(curves, lasting) if l]
    rr = [["items in the ramp study", n], ["new items started by 2023-01", sum(1 for i in new if first[i] <= HALF_START_MAX)], ["share reaching half of their peak in the launch month", sum(1 for h in half if h == 0) / n],
          ["share reaching half within 3 months (months 0 to 2)", sum(1 for h in half if h <= 2) / n], ["median months to half of peak", median(half)], ["quartile 1", quantile(half, 0.25)],
          ["quartile 3", quantile(half, 0.75)], ["share whose peak is within the first 12 months", sum(1 for p in peakk if p < 12) / n], ["share whose peak is in months 24 to 35", sum(1 for p in peakk if p >= 24) / n],
          ["slow starters (not at half of their peak in the launch month)", len(slow)], ["median months to half of peak, slow starters", median(slow)], ["slow starters quartile 1", quantile(slow, 0.25)],
          ["slow starters quartile 3", quantile(slow, 0.75)], ["share of slow starters reaching half within 6 months", sum(1 for h in slow if h <= 6) / len(slow)], ["items in the ramp study that lasted 24 months or more", len(lc)]]
    write("ramp.csv", ["key", "value"], rr)
    write("ramp_half.csv", ["months_to_half_of_peak", "items", "share"], [[lab, sum(1 for h in half if lo <= h <= hi), sum(1 for h in half if lo <= h <= hi) / n] for lab, lo, hi in (("0", 0, 0), ("1", 1, 1), ("2", 2, 2), ("3-5", 3, 5), ("6-11", 6, 11), ("12-35", 12, 35))])
    write("ramp_curve.csv", ["month_since_launch", "median_share_of_peak", "median_stores", "median_share_of_peak_lasting_24"],
          [[k, median([c[k] for c in curves]), median([s[k] for s in scurves]), median([c[k] for c in lc])] for k in range(36)])

    # ---- the trap: silent months
    runs_int, runs_term = [], []
    for i, a in act.items():
        for x, y in zip(a, a[1:]):
            if y - x > 1:
                runs_int.append((i, x, y - x - 1))
        if NM - 1 - last[i] > 0:
            runs_term.append(NM - 1 - last[i])
    grow = []
    for g in (1, 2, 3, 6, 12, 24):
        a_ = sum(1 for _, _, L in runs_int if L >= g)
        b_ = sum(1 for L in runs_term if L >= g)
        grow.append([g, a_, b_, a_ / (a_ + b_)])
    write("gap_rules.csv", ["gap_rule_months", "internal_runs_that_return", "terminal_runs", "false_share"], grow)
    lens = [L for _, _, L in runs_int]
    write("gap_lengths.csv", ["length", "runs"], [[lab, sum(1 for L in lens if lo <= L <= hi)] for lab, lo, hi in (("1", 1, 1), ("2", 2, 2), ("3-5", 3, 5), ("6-11", 6, 11), ("12-23", 12, 23), ("24+", 24, 10 ** 9))])
    brow = []
    for name, lo, hi in BANDS:
        tot = sil = 0
        for i, a in act.items():
            s = set(a)
            for m in a:
                if m < last[i] and lo <= stores[i][m] <= hi:
                    tot += 1
                    sil += (m + 1) not in s
        brow.append([name, tot, sil, sil / tot])
    write("silent_by_stores.csv", ["stores_buying_that_month", "item_months", "next_month_silent", "share_silent"], brow)
    # ---- relabels: a new item number with the description of an item that ended within 6 months
    bydesc = defaultdict(list)
    for i in act:
        if i in info:
            bydesc[info[i]["description"].strip().upper()].append(i)
    succ = {}
    for i in new:
        if i in info:
            ds = [j for j in bydesc[info[i]["description"].strip().upper()] if j != i and disc[j] and abs(first[i] - last[j]) <= 6]
            succ[i] = bool(ds)
    rrows = []
    for y in range(2013, 2026):
        its = [i for i in succ if first[i] // 12 + 2012 == y]
        rrows.append([y, len(its), sum(succ[i] for i in its)])
    write("relabels.csv", ["year", "new_items", "with_predecessor_of_same_description"], rrows)
    ys = [i for i in succ if first[i] <= 155]
    write("summary.csv", ["key", "value"], [("median lifetime of discontinued new items, months", median(dl)), ("mean lifetime of discontinued new items, months", sum(dl) / len(dl)), ("new items", len(new)), ("last month", label(NM - 1)), ("new items 2013-2024 with a same-description predecessor", sum(succ[i] for i in ys)), ("new items 2013-2024 matched", len(ys))])
    print(open(os.path.join(R, "km_groups.csv")).read())
    print(open(os.path.join(R, "gap_rules.csv")).read())
    print(open(os.path.join(R, "silent_by_stores.csv")).read())
    print(open(os.path.join(R, "yearly.csv")).read())
    print(open(os.path.join(R, "ramp.csv")).read())
    print(open(os.path.join(R, "pareto_stability.csv")).read())


if __name__ == "__main__":
    main()
