"""Published geography and period stay attached to every indicator."""
import csv
from gis import DATA

def records():
    path = DATA / "pcbs.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))

def lookup(indicator, code, period):
    return [dict(row, value=int(row["value"])) for row in records()
            if row["indicator"] == indicator and row["code"] == str(code)
            and row["period"] == str(period)]

def apartment_share(code, period):
    total = lookup("occupied_housing_units",code,period)
    apartments = lookup("occupied_apartments",code,period)
    if not total or not apartments:
        return []
    return [dict(total[0],indicator="occupied_apartment_share",unit="percent",
                 value=ratio(apartments[0]["value"],total[0]["value"]),
                 occupied_units=total[0]["value"],apartments=apartments[0]["value"])]

def children_share(code, period):
    needed = [lookup(indicator,code,period) for indicator in ("census_population","age_5_9","age_10_14")]
    if not all(needed):
        return []
    total, young, older = [group[0] for group in needed]
    return [dict(total,indicator="children_5_14_share",unit="percent",value=ratio(
                 young["value"]+older["value"],total["value"]),census_total=total["value"],
                 age_5_9=young["value"],age_10_14=older["value"])]

def growth(start, end):
    absolute = end - start
    return absolute, absolute / start * 100 if start else None

def rank(start, end, codes):
    before = {r["code"]: r for r in records() if r["indicator"] == "population_projection"
              and r["period"] == str(start) and r["code"] in codes}
    rows = []
    for code, initial in before.items():
        for final in lookup("population_projection", code, end):
            change, percent = growth(int(initial["value"]), final["value"])
            rows.append(dict(final, start_year=start, end_year=end, start_population=int(initial["value"]),
                             absolute_growth=change, percentage_growth=percent))
    return sorted(rows, key=lambda r: r["absolute_growth"], reverse=True)

def ratio(numerator, denominator, multiplier=100):
    return numerator / denominator * multiplier if numerator is not None and denominator and denominator > 0 else None


