import json
from pathlib import Path
from decimal import Decimal
from itertools import product

BASE = Path(__file__).resolve().parent.parent

def extract(dataset, filters):
    data = json.loads(
        (BASE / "data" / f"{dataset}.json").read_text()
    )

    dimensions = data["id"]
    sizes = data["size"]
    axes = []

    for dim in dimensions:
        index = data["dimension"][dim]["category"]["index"]
        codes = sorted(index, key=index.get)
        axes.append(codes)

    results = {}

    for position, codes in enumerate(product(*axes)):
        row = dict(zip(dimensions, codes))

        if not all(row.get(k) == v for k, v in filters.items()):
            continue

        value = data["value"].get(str(position))

        if value is not None:
            results[row["time"]] = Decimal(str(value))

    return dict(sorted(results.items()))

annual = extract("lc_lci_lev", {
    "freq": "A",
    "unit": "NAC",
    "lcstruct": "D1_D4_MD5",
    "nace_r2": "F",
    "geo": "RO"
})

quarterly = extract("lc_lci_r2_q", {
    "freq": "Q",
    "s_adj": "SCA",
    "unit": "I20",
    "lcstruct": "D1_D4_MD5",
    "nace_r2": "F",
    "geo": "RO"
})

print("COST ORAR - CONSTRUCTII - ROMANIA")
print("--------------------------------")

for period, value in annual.items():
    print(period, "|", value, "lei/ora")

print("\nINDICE TRIMESTRIAL (2020 = 100)")
print("--------------------------------")

for period, value in quarterly.items():
    print(period, "|", value)

valid_years = []

for year, cost in annual.items():
    periods = [f"{year}-Q{i}" for i in range(1, 5)]

    if cost.is_finite() and cost > 0 and all(
        q in quarterly
        and quarterly[q].is_finite()
        and quarterly[q] > 0
        for q in periods
    ):
        valid_years.append(year)

if not valid_years:
    raise RuntimeError("Niciun an de referinta complet")

base_year = max(valid_years)

base_indices = [
    quarterly[f"{base_year}-Q{i}"]
    for i in range(1, 5)
]

base_index = sum(base_indices) / Decimal(4)

latest_period = max(quarterly)
latest_index = quarterly[latest_period]

if not latest_index.is_finite() or latest_index <= 0:
    raise RuntimeError("Indice trimestrial invalid")

if latest_period < f"{base_year}-Q4":
    raise RuntimeError("Date trimestriale insuficiente")

from datetime import date

today = date.today()

current_quarter = (
    today.year * 4 + (today.month - 1) // 3
)

year, quarter = latest_period.split("-Q")

data_quarter = (
    int(year) * 4 + int(quarter) - 1
)

lag = current_quarter - data_quarter

if lag < 0:
    raise RuntimeError("Perioada Eurostat din viitor")

if lag > 3:
    raise RuntimeError("Date Eurostat prea vechi")

if today.year - int(base_year) > 2:
    raise RuntimeError("An de referinta prea vechi")

print("Vechime indice:", lag, "trimestre")
print("Verificare actualitate: OK")

latest_year, latest_q = latest_period.split("-Q")
y = int(latest_year)
q = int(latest_q)

previous_period = (
    f"{y}-Q{q-1}" if q > 1 else f"{y-1}-Q4"
)

if previous_period not in quarterly:
    raise RuntimeError("Trimestrul precedent lipseste")

previous_index = quarterly[previous_period]

if not previous_index.is_finite() or previous_index <= 0:
    raise RuntimeError("Indice precedent invalid")

variation = (
    latest_index / previous_index - Decimal(1)
) * Decimal(100)

if abs(variation) > Decimal(15):
    raise RuntimeError(
        f"Variatie trimestriala anormala: {variation:.2f}%"
    )

print("Trimestru precedent:", previous_period)
print("Indice precedent:", previous_index)
print("Variatie trimestriala:", round(variation, 2), "%")
print("Verificare variatie: OK")

estimated = annual[base_year] * latest_index / base_index

print()
print("CALCUL COST ORAR ACTUALIZAT")
print("--------------------------------")
print("An de referinta:", base_year)
print("Cost orar anual:", annual[base_year])
print("Indice mediu anual:", round(base_index, 2))
print("Ultimul trimestru:", latest_period)
print("Indice actual:", latest_index)
print("Cost orar estimat:", round(estimated, 2), "lei/ora")
