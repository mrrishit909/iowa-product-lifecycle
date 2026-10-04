# How Long Does a New Iowa Liquor Item Last?

Every spirits item (a bottle size of a brand) that Iowa's grocery, liquor and convenience stores bought from the state between 2012 and 2025: 15,330 items, 33.3 million invoice lines. Six questions:
- how many items are on sale each month, and how many are introduced and discontinued each year;
- how long a new item lasts (Kaplan-Meier survival, with the items still on sale counted as censored, not as survivors or failures);
- what share of revenue comes from items younger than two years;
- how concentrated revenue is over items (Pareto) and whether the same items stay on top;
- how a new item's sales ramp up, in months to half of its peak;
- the trap: a month without a sale is not a discontinuation, because the "sale" here is a store's order.

The questions follow GeeksforGeeks' "Active Product Sales Analysis" (which products are active, and how that changes), answered from the same data as the sister project iowa-liquor-forecast. The page with the results and the charts is the build log:

Build log: https://mrrishit909.github.io/projects/iowa-product-lifecycle/

## Data

Iowa Liquor Sales, State of Iowa, Iowa Data Hub (https://data.iowa.gov, files served from idh-be.iowa.gov; the old Socrata resource m3tr-qhgy has moved there and is split into one dataset per year, ids 1249 to 1262 for 2012 to 2025; catalog pages such as https://catalog.data.gov/dataset/iowa-liquor-sales-2024). Publisher: Alcohol Operations Bureau. Each dataset describes itself as "the spirits purchase information of Iowa Class E liquor licensees by product and date of purchase", and its metadata names the licence: Creative Commons Attribution 4.0 (https://creativecommons.org/licenses/by/4.0/). The portal's own terms-of-use page could not be fetched (it returns 404), so CC BY 4.0 as stated in the metadata is the licence relied on. Cite: State of Iowa, Iowa Liquor Sales, Iowa Data Hub, accessed 2026-10-04. The files are 9.4 GB (checksums in `results/pull.json`; the same download as the sister project, whose aggregates were copied here) and are not committed; `download.py` fetches them and `aggregate.py` reduces them to sums per item and month (plus the number of distinct stores that bought the item), per store and month, per item description. Only the small tables in `results/` are committed.

```
./venv/bin/pip install pandas numpy duckdb matplotlib certifi      # in a venv
./venv/bin/python download.py    # data/raw/*.zip   (about 30 minutes)
./venv/bin/python aggregate.py   # data/agg/*.csv   (about 3 minutes)
./venv/bin/python analyze.py     # results/*        (a few seconds)
./venv/bin/python check.py       # a few minutes, plain Python
./venv/bin/python charts.py
```

## Steps

1. **Download** the 14 yearly files with their checksums (shared with iowa-liquor-forecast).
2. **Audit and aggregate.** Whole-row duplicates are removed (the files repeat many lines from 2020), then sums per item and month.
3. **Define the lifecycle.** An item is active in a month if its dollars that month are positive. The files start in January 2012, so an item sold then has an unknown introduction date: a *new item* is one with no sale in the 12 months before its first (12,185 items first sold in 2013 or later). An item is *discontinued* if it has no sale in the 12 months after its last sale, all of which must lie inside the data; an item whose last sale is later is right-censored at December 2025.
4. **Survival.** A Kaplan-Meier estimate of how long new items stay on sale (months from the first to the last sale), written by hand with Greenwood standard errors, overall and by introduction period, product family, and the number of stores that bought the item in its first month; with gap rules of 6 and 24 months for comparison.
5. **Revenue.** The share from new items in their first 24 months; Pareto shares, items needed for 80 percent and the Gini coefficient for every year; the overlap of the top items between years.
6. **Ramp.** For new items that started by January 2023 and lasted 12 months or more: the trailing three-month mean of monthly dollars, and the months from launch to the first time it reaches half of its maximum over the first 36 months.
7. **The silent months.** How often an item is silent the next month by the number of stores that bought it; what share of "discontinued" items come back, by gap rule.
8. **Check.** `check.py` recomputes everything in plain Python: 239,207 numbers.
9. **Charts.**

## Results

- **Items on sale.** 1,594 items sold in January 2012 and 3,271 in December 2025, but "active" depends on the definition: 5,046 items sold in the twelve months to December 2025 (the whole of 2025: 5,046). 933 new items appeared in 2013 and 1,095 in 2024 (most: 1,209 in 2023); 606 were discontinued in 2013 and 1,417 in 2024, so introductions outnumbered discontinuations every year to 2022, were level in 2023 (1,209 against 1,224) and fell behind in 2024. 7,938 of 15,330 items have at least one silent month between their first and last sale.
- **A new item lasts a median of 21 months.** 66% of the 12,185 new items are still on sale after a year, 39% after three and 29% after five (Kaplan-Meier). Averaging the lifetimes of the discontinued items alone gives a median of 12 months, because it leaves out the 4,037 items still on sale. The introduction periods 2013-2016, 2017-2020 and 2021-2025 look the same (40%, 37% and 39% after three years).
- **A wide launch lasts longer.** Items bought by 1 or 2 stores in their first month have a median of 18 months and 36% survive three years; by 3 to 17 stores, 20 months and 37%; by 18 or more, 32 months and 47%. Among the five largest product families the median runs from 19 months to 33 (tequila 33, liqueurs 29, rum 24, whiskey 22, vodka 19). The answer depends on the gap rule: with 6 months of silence as the rule the median is 19 months (35% survive three years), with 12 months, 21 (39%), and with 24 months, 32 (47%).
- **New items are a small part of revenue.** Items in their first two years bring in 5.9% to 10.1% of each year's dollars (2014 to 2025; 10.1% in 2025), against 25% to 37% of the items active each December.
- **Revenue is concentrated, and stays so.** The top 1 percent of items bring in 31% to 34% of a year's dollars, the top 10 percent 76% to 78% and the top 20 percent 87% to 90%; 354 items (11.3%) make 80 percent in 2012 and 641 (12.7%) in 2025; the Gini coefficient is 0.84 to 0.86. The same items stay on top: 86% to 96% of one year's top 100 are in the next year's, 90% to 96% of the items making 80 percent do again, and the rank correlation of revenue between consecutive years is 0.92 to 0.96.
- **New items do not ramp up; they start high and fall.** Of 5,880 new items that lasted a year, 65% reach half of their peak in the launch month itself and 83% within three months; the median is 0 months. The 2,049 slow starters take a median of 3 months (68% within six). 74% peak within the first year, only 13% in months 24 to 35; the median item's sales are at 50% of its peak after one month and 23% after five, which may be stores stocking up at launch (not tested).
- **A silent month is mostly a store not ordering.** After a month in which one store bought an item, 63% of the time no store buys it the next month; for 2 to 4 stores 21%, for 5 to 19 2.4%, for 20 to 99 1.0% and for 100 or more 0.8%. If an item were declared discontinued after one silent month, 74% of those items would sell again; after 3 months 60%, after 6 47%, after 12 27% and after 24 13% (a lower bound, since an item may return after the data ends).
- **A new item number is not always a new product.** 691 of 11,170 new items first sold in 2013 to 2024 (6.2%) carry exactly the description of another item discontinued within six months before or after (relabels, packaging or size changes).

## Not done, and caveats

- These are the state's sales to stores, not shoppers' purchases, and the unit is an item number: a repackaged product gets a new number, so some "introductions" and "discontinuations" are the same product (the relabel count above is a floor: only exact descriptions are matched). Item numbers are kept as strings; one is not numeric (x904631).
- The January 2012 start truncates the data on the left: items sold then are not counted as introductions or in the survival curves, and the items first sold during 2012 (introduction date unknown) are left out of both as well. The share of revenue from young items starts in 2014 and counts items first sold in 2012 as old.
- Discontinuation needs 12 silent months to be observed, so none can be recorded for 2025 and the survival curves treat items last sold in 2025 as censored at December 2025. The estimate is sensitive to the gap rule, as shown.
- The ramp study keeps only new items that lasted at least a year and started by January 2023, so it describes survivors; the launch month is usually partial (an item launched mid-month shows less); and monthly dollars are noisy, hence the trailing mean.
- Survival by launch breadth uses the number of stores in the first month, known at launch; product families are keyword groups of the category names (whiskey, vodka, rum, tequila, gin, brandy, liqueur, cocktail, other). Nothing is adjusted for price, size or brand owner, and no causes are claimed.
- The 2021 and 2024 files come from the json endpoint, and the whole-row removal also drops a genuine repeat of an identical line; both are as in the sister project.
- The dollars are nominal. Nothing from the data is committed, only summaries; the licence is as stated above.
