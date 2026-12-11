#!/bin/bash
# Statistiques agrégées de toutes les instances Kepchup, en lecture seule.
#
#   bash stats_kepchup.sh                     # depuis le 1er janvier 2023
#   bash stats_kepchup.sh 2012-01-01          # depuis une autre date
#   bash stats_kepchup.sh 2023-01-01 kepchup_coppet kepchup_vevey   # instances choisies
#
# Sans liste, toutes les virtualenvs « kepchup_* » sont parcourues ; celles qui
# n'ont pas la commande count_registrations (pas une instance, ou pas encore
# déployée) sont signalées et ignorées.

START_DIR="$PWD"
SINCE="${1:-2023-01-01}"
shift 2>/dev/null
# chemin ABSOLU : workon change de dossier à chaque instance
OUT="$HOME/stats_kepchup_$(date +%Y%m%d_%H%M%S).jsonl"

if ! type workon >/dev/null 2>&1; then
	for f in /usr/local/bin/virtualenvwrapper.sh /usr/bin/virtualenvwrapper.sh "$HOME/.local/bin/virtualenvwrapper.sh"; do
		[ -f "$f" ] && . "$f" && break
	done
fi

if [ $# -gt 0 ]; then
	PROJECTS="$*"
else
	PROJECTS=$(lsvirtualenv -b 2>/dev/null | grep '^kepchup_' | sort)
fi

: > "$OUT"
for project in $PROJECTS
do
	workon "$project" >/dev/null 2>&1 || { echo "!! $project : virtualenv introuvable" >&2; continue; }
	if [ -f sportfac/manage.py ]; then MANAGE=sportfac/manage.py; else MANAGE=manage.py; fi
	LINE=$(python "$MANAGE" count_registrations --since "$SINCE" --json 2>/dev/null | grep '^{')
	if [ -n "$LINE" ]; then
		printf '%s\n' "$LINE" | KC_INSTANCE="$project" python -c "import json,os,sys; d=json.load(sys.stdin); d['instance']=os.environ['KC_INSTANCE']; print(json.dumps(d))" >> "$OUT"
		echo "ok $project"
	else
		echo "-- $project : ignoré (pas d'instance Kepchup ou commande absente)" >&2
	fi
	deactivate
done
cd "$START_DIR"

echo
python3 - "$OUT" <<'EOF'
import json, sys
from collections import defaultdict

rows = {}
for line in open(sys.argv[1], encoding="utf-8"):
    if line.startswith("{"):
        r = json.loads(line)
        rows[r["instance"]] = r

keys = ("registrations", "children", "families")
tot = {k: sum(r[k] for r in rows.values()) for k in keys}
by_year = defaultdict(int)
for r in rows.values():
    for p in r["periods"]:
        by_year[p["start"][:4]] += p["registrations"]

since = ", ".join(sorted({r["since"] for r in rows.values()}))
print(f"Depuis le {since} - {len(rows)} instances")
print(f"{'instance':<28} {'inscriptions':>12} {'enfants':>9} {'familles':>9}")
for name, r in sorted(rows.items()):
    print(f"{name:<28} {r['registrations']:>12} {r['children']:>9} {r['families']:>9}")
print(f"{'TOTAL':<28} {tot['registrations']:>12} {tot['children']:>9} {tot['families']:>9}")
print("Inscriptions par année de début de période (toutes instances) :")
for y in sorted(by_year):
    print(f"  {y}  {by_year[y]:>7}")
EOF
echo
echo "Détail par période : $OUT"
