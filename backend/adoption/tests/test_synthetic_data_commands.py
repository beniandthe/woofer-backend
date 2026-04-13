from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase
from django.utils import timezone

from adoption.models import Organization, Pet


class PurgeSyntheticDataCommandTests(TestCase):
    def setUp(self):
        self.synthetic_org = Organization.objects.create(
            source="BENCH",
            source_org_id="bench-org-1",
            name="Benchmark Org",
            is_active=True,
        )
        self.real_org = Organization.objects.create(
            source="RESCUEGROUPS",
            source_org_id="real-org-1",
            name="Real Org",
            is_active=True,
        )
        Pet.objects.create(
            source="BENCH",
            external_id="bench-pet-1",
            organization=self.synthetic_org,
            name="Benchmark Pet 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="Synthetic",
            temperament_tags=[],
        )
        Pet.objects.create(
            source="RESCUEGROUPS",
            external_id="real-pet-1",
            organization=self.real_org,
            name="Real Pet 1",
            species=Pet.Species.DOG,
            status=Pet.Status.ACTIVE,
            listed_at=timezone.now(),
            photos=[],
            ai_description="Real",
            temperament_tags=[],
        )

    def test_purge_synthetic_data_dry_run_keeps_rows(self):
        out = StringIO()

        call_command("purge_synthetic_data", "--dry-run", stdout=out)

        self.assertEqual(Pet.objects.filter(source="BENCH").count(), 1)
        self.assertEqual(Organization.objects.filter(source="BENCH").count(), 1)
        self.assertIn("Dry run only", out.getvalue())

    def test_purge_synthetic_data_requires_yes(self):
        with self.assertRaises(CommandError):
            call_command("purge_synthetic_data")

    def test_purge_synthetic_data_deletes_only_synthetic_sources(self):
        out = StringIO()

        call_command("purge_synthetic_data", "--yes", stdout=out)

        self.assertEqual(Pet.objects.filter(source="BENCH").count(), 0)
        self.assertEqual(Organization.objects.filter(source="BENCH").count(), 0)
        self.assertEqual(Pet.objects.filter(source="RESCUEGROUPS").count(), 1)
        self.assertEqual(Organization.objects.filter(source="RESCUEGROUPS").count(), 1)
        self.assertIn("Synthetic data deleted", out.getvalue())


class ProfileAppQueriesCommandTests(TestCase):
    def test_profile_app_queries_rolls_back_seed_data_by_default(self):
        out = StringIO()

        call_command(
            "profile_app_queries",
            "--username",
            "profilebench",
            "--seed-pets",
            "5",
            "--seed-orgs",
            "2",
            "--feed-limit",
            "3",
            stdout=out,
        )

        self.assertEqual(Pet.objects.filter(source="BENCH").count(), 0)
        self.assertEqual(Organization.objects.filter(source="BENCH").count(), 0)
        self.assertIn("rolled back", out.getvalue())

    def test_profile_app_queries_can_persist_seed_data_when_explicitly_requested(self):
        out = StringIO()

        call_command(
            "profile_app_queries",
            "--username",
            "profilebenchpersist",
            "--seed-pets",
            "3",
            "--seed-orgs",
            "1",
            "--feed-limit",
            "2",
            "--persist-seed",
            stdout=out,
        )

        self.assertEqual(Pet.objects.filter(source="BENCH").count(), 3)
        self.assertEqual(Organization.objects.filter(source="BENCH").count(), 1)


class SeedDemoCommandTests(TestCase):
    def test_seed_demo_requires_explicit_allow_flag(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo")

    def test_seed_demo_creates_rows_only_with_allow_flag(self):
        call_command("seed_demo", "--allow-synthetic")

        self.assertEqual(Pet.objects.filter(source="DEMO").count(), 12)
        self.assertEqual(Organization.objects.filter(source="DEMO").count(), 1)
