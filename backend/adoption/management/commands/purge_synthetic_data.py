from django.core.management.base import BaseCommand, CommandError

from adoption.models import Organization, Pet


DEFAULT_SOURCES = ["BENCH", "DEMO", "DBG"]


class Command(BaseCommand):
    help = "Delete synthetic pets and organizations from the local development database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            action="append",
            dest="sources",
            help="Synthetic source to purge. Repeat for multiple sources. Defaults to BENCH, DEMO, DBG.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would be deleted without changing the database.",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Confirm deletion of the matching synthetic rows.",
        )

    def handle(self, *args, **options):
        sources = options["sources"] or DEFAULT_SOURCES
        normalized_sources = []
        for source in sources:
            candidate = (source or "").strip().upper()
            if candidate and candidate not in normalized_sources:
                normalized_sources.append(candidate)

        if not normalized_sources:
            raise CommandError("No sources were provided to purge.")

        pet_qs = Pet.objects.filter(source__in=normalized_sources)
        org_qs = Organization.objects.filter(source__in=normalized_sources)

        pet_count = pet_qs.count()
        org_count = org_qs.count()

        self.stdout.write(f"Sources: {', '.join(normalized_sources)}")
        self.stdout.write(f"Pets matched: {pet_count}")
        self.stdout.write(f"Organizations matched: {org_count}")

        if options["dry_run"]:
            self.stdout.write(self.style.WARNING("Dry run only. No rows were deleted."))
            return

        if not options["yes"]:
            raise CommandError("Refusing to delete synthetic data without --yes.")

        pet_delete_summary = pet_qs.delete()
        org_delete_summary = org_qs.delete()

        self.stdout.write(self.style.SUCCESS("Synthetic data deleted."))
        self.stdout.write(f"Pet delete summary: {pet_delete_summary[0]}")
        self.stdout.write(f"Organization delete summary: {org_delete_summary[0]}")
