"""Compte inscriptions, enfants et familles depuis une date, pour les chiffres du site vitrine.

Lecture seule : aucune écriture en base.

Sur chaque déploiement :

    python sportfac/manage.py count_registrations --settings=sportfac.settings.montreux
    python sportfac/manage.py count_registrations --since 2023-01-01 --json >> totaux.jsonl

puis scripts/aggregate_totals.py totaux.jsonl pour additionner les instances.

Ce qui est compté :
- inscriptions : validées par la famille ou confirmées par un administrateur
  (statuts « valid » et « confirmed »), créées à partir de --since ; annulées et
  en attente exclues. Somme sur toutes les périodes.
- familles : comptes famille distincts sur l'ensemble des périodes (les comptes
  vivent dans le schéma partagé, un même compte n'est compté qu'une fois).
- enfants : les enfants sont recréés à chaque période, on les dédoublonne entre
  périodes par leur identifiant scolaire cantonal (id_lagapeo) quand il existe,
  sinon par famille + date de naissance + prénom. C'est une estimation.
"""

import json
from datetime import date
from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.utils import timezone
from django_tenants.utils import schema_context

from backend.models import YearTenant
from registrations.models import Registration


def child_key(row):
    if row["child__id_lagapeo"]:
        return ("lagapeo", row["child__id_lagapeo"])
    return (
        "famille",
        row["child__family_id"],
        row["child__birth_date"],
        (row["child__first_name"] or "").strip().lower(),
    )


class Command(BaseCommand):
    help = "Compte inscriptions, enfants et familles depuis une date (lecture seule)."

    def add_arguments(self, parser):
        parser.add_argument("--since", default="2023-01-01", help="Date ISO (AAAA-MM-JJ), défaut 2023-01-01.")
        parser.add_argument("--json", action="store_true", help="Une ligne JSON sur stdout, pour agréger.")

    def handle(self, *args, **options):
        try:
            since = date.fromisoformat(options["since"])
        except ValueError as exc:
            raise CommandError("--since doit être au format AAAA-MM-JJ") from exc
        since_dt = timezone.make_aware(datetime.combine(since, datetime.min.time()))

        instance = (settings.SETTINGS_MODULE or "").rsplit(".", 1)[-1]
        periods = []
        all_families = set()
        all_children = set()
        for tenant in YearTenant.objects.filter(end_date__gte=since).order_by("start_date"):
            with schema_context(tenant.schema_name):
                qs = Registration.objects.validated().filter(created__gte=since_dt)
                rows = list(
                    qs.values(
                        "child_id",
                        "child__id_lagapeo",
                        "child__family_id",
                        "child__birth_date",
                        "child__first_name",
                    )
                )
            families = {r["child__family_id"] for r in rows if r["child__family_id"]}
            children = {child_key(r) for r in rows}
            all_families |= families
            all_children |= children
            periods.append(
                {
                    "period": str(tenant),
                    "start": tenant.start_date.isoformat(),
                    "end": tenant.end_date.isoformat(),
                    "registrations": len(rows),
                    "children": len(children),
                    "families": len(families),
                }
            )

        result = {
            "instance": instance,
            "since": since.isoformat(),
            "registrations": sum(p["registrations"] for p in periods),
            "children": len(all_children),
            "families": len(all_families),
            "periods": periods,
        }
        if options["json"]:
            self.stdout.write(json.dumps(result))
            return

        self.stdout.write(f"{instance} — depuis le {since:%d.%m.%Y}")
        for p in periods:
            self.stdout.write(
                f"  {p['period']:<18} {p['registrations']:>6} inscriptions  "
                f"{p['children']:>5} enfants  {p['families']:>5} familles"
            )
        self.stdout.write(
            f"  {'TOTAL':<18} {result['registrations']:>6} inscriptions  "
            f"{result['children']:>5} enfants  {result['families']:>5} familles (distincts sur la durée)"
        )
