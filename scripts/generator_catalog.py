import json
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from datetime import date

from analiza_eurostat import estimated, latest_period, base_year

BASE = Path(__file__).resolve().parent.parent

config = json.loads(
    (BASE / "data/norme_productivitate.json").read_text(),
    parse_float=Decimal
)

original = json.loads(
    (BASE / "tarife.json").read_text()
)

D = lambda x: Decimal(str(x))

def key(w):
    return w["category"], w["name"], w["unit"]

norms = {key(w): w for w in config["works"]}

assert len(config["works"]) == 75
assert len(norms) == 75
assert len(original["rates"]) == 75
assert len({key(w) for w in original["rates"]}) == 75
assert set(norms) == {key(w) for w in original["rates"]}

indirect = D(config["indirect_percent"])
markup = D(config["markup_percent"])

assert 0 <= indirect <= 100
assert 0 <= markup <= 100

hourly = estimated * (1 + indirect / 100) * (1 + markup / 100)

sources = [
    "https://ec.europa.eu/eurostat/databrowser/view/lc_lci_lev/default/table",
    "https://ec.europa.eu/eurostat/databrowser/view/lc_lci_r2_q/default/table"
]

today = date.today().isoformat()
rates = []

for entry in original["rates"]:
    work = norms[key(entry)]
    hours = D(work["hours"])

    assert hours.is_finite() and hours > 0

    price = (hours * hourly).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    assert price.is_finite() and 0 < price <= 1000000000

    rates.append({
        "category": entry["category"],
        "name": entry["name"],
        "unit": entry["unit"],
        "price": str(price),
        "sources": sources,
        "updated_at": today
    })

catalog = {
    "schema_version": 1,
    "catalog_version": original["catalog_version"] + 1,
    "country": "RO",
    "currency": "RON",
    "vat_included": False,
    "updated_at": today,
    "status": "experimental",
    "methodology": {
        "author": "Toolbox Professional",
        "reference_year": base_year,
        "reference_quarter": latest_period,
        "hourly_cost": str(round(estimated, 4)),
        "indirect_percent": str(indirect),
        "markup_percent": str(markup),
        "productivity_status": "unvalidated",
        "description": (
            "Estimari proprii bazate pe costul orar Eurostat "
            "si ipoteze experimentale de productivitate. "
            "Nu reprezinta tarife publicate de Eurostat."
        )
    },
    "rates": rates
}

def comparable(data):
    result = {
        k: v for k, v in data.items()
        if k not in ("catalog_version", "updated_at")
    }

    result["rates"] = sorted(
        [
            {
                k: v for k, v in row.items()
                if k != "updated_at"
            }
            for row in data["rates"]
        ],
        key=key
    )

    return result

target = BASE / "data/tarife_experimental.json"

previous = original

if target.exists():
    candidate = json.loads(target.read_text())

    if candidate["catalog_version"] >= original["catalog_version"]:
        previous = candidate

previous_period = previous.get(
    "methodology", {}
).get("reference_quarter")

if previous_period and latest_period < previous_period:
    raise RuntimeError(
        f"Regresie statistica: {previous_period} -> {latest_period}"
    )

print("Verificare regresie statistica: OK")

if comparable(previous) == comparable(catalog):
    print()
    print("Date economice neschimbate.")
    print("Versiune pastrata:", previous["catalog_version"])
    print("Actualizare necesara: NU")
    raise SystemExit(0)

catalog["catalog_version"] = previous["catalog_version"] + 1

print("Modificari detectate.")
print("Actualizare necesara: DA")

temporary = target.with_suffix(".tmp")

temporary.write_text(
    json.dumps(catalog, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

temporary.replace(target)

print()
print("CATALOG EXPERIMENTAL GENERAT")
print("=" * 60)
print("Lucrari:", len(rates))
print("Versiune:", catalog["catalog_version"])
print("Perioada:", latest_period)
print("Tarif orar:", round(hourly, 2), "lei")
print("Fisier:", target)
print("Dimensiune:", target.stat().st_size, "bytes")
print("Publicare GitHub: NU")
