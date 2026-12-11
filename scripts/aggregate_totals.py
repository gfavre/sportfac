#!/usr/bin/env python3
"""Additionne les lignes JSON produites par « count_registrations --json ».

    python3 scripts/aggregate_totals.py totaux.jsonl

Si une instance apparaît plusieurs fois (commande relancée), seule sa dernière
ligne est gardée. Familles et enfants sont distincts à l'intérieur d'une
instance ; entre deux instances (bases séparées), une même famille compte deux fois.
"""

import json
import sys
from collections import defaultdict


def main(path):
    by_instance = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line.startswith("{"):
                row = json.loads(line)
                by_instance[row["instance"]] = row

    by_year = defaultdict(int)
    for row in by_instance.values():
        for p in row["periods"]:
            by_year[p["start"][:4]] += p["registrations"]

    totals = {k: sum(r[k] for r in by_instance.values()) for k in ("registrations", "children", "families")}
    since = {r["since"] for r in by_instance.values()}
    print(f"Depuis : {', '.join(sorted(since))}")
    print(f"{'instance':<20} {'inscriptions':>12} {'enfants':>9} {'familles':>9}")
    for name, row in sorted(by_instance.items()):
        print(f"{name:<20} {row['registrations']:>12} {row['children']:>9} {row['families']:>9}")
    print(f"{'TOTAL':<20} {totals['registrations']:>12} {totals['children']:>9} {totals['families']:>9}")
    print("Inscriptions par année de début de période :")
    for year in sorted(by_year):
        print(f"  {year}  {by_year[year]:>7}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: aggregate_totals.py totaux.jsonl")
    main(sys.argv[1])
