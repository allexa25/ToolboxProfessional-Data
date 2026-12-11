import json
import requests
from pathlib import Path
from datetime import date

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"

DATA.mkdir(exist_ok=True)

API = (
    "https://ec.europa.eu/eurostat/api/"
    "dissemination/statistics/1.0/data/"
)

datasets = ["lc_lci_lev", "lc_lci_r2_q"]
downloaded = {}

for dataset in datasets:
    print("Descarcare:", dataset)

    response = requests.get(
        API + dataset,
        params={
            "lang": "EN",
            "geo": "RO",
            "nace_r2": "F",
            "sinceTimePeriod": str(date.today().year - 3)
        },
        timeout=90
    )

    response.raise_for_status()
    data = response.json()

    if data.get("class") != "dataset":
        raise RuntimeError("Raspuns Eurostat invalid")

    if not data.get("value"):
        raise RuntimeError("Date Eurostat indisponibile")

    if not data.get("updated"):
        raise RuntimeError("Data actualizarii lipseste")

    downloaded[dataset] = data

    print("Actualizare:", data["updated"])
    print("Observatii:", len(data["value"]))

for dataset, data in downloaded.items():
    target = DATA / f"{dataset}.json"
    temporary = target.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    temporary.replace(target)

print("\nACTUALIZARE EUROSTAT REUSITA")
