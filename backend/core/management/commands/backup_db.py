import sqlite3
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


class Command(BaseCommand):
    help = "Write a consistent copy of the SQLite database and check it. Safe while the server runs."

    def add_arguments(self, parser):
        parser.add_argument("--to", default=str(settings.BASE_DIR.parent / "backups"), help="Destination folder")

    def handle(self, *args, **options):
        database = settings.DATABASES["default"]
        if not database["ENGINE"].endswith("sqlite3"):
            raise CommandError("This command covers SQLite. For PostgreSQL use pg_dump (see DEPLOYMENT_GUIDE.md).")
        source_path = Path(database["NAME"])
        if not source_path.is_file():
            raise CommandError(f"Database file not found: {source_path}")
        folder = Path(options["to"])
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"db-{timezone.localtime():%Y%m%d-%H%M%S-%f}.sqlite3"
        source = sqlite3.connect(source_path.resolve().as_uri() + "?mode=ro", uri=True)
        copy = sqlite3.connect(target)
        try:
            source.backup(copy)
            result = copy.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            source.close()
            copy.close()
        if result != "ok":
            raise CommandError(f"Backup failed the integrity check: {result}")
        self.stdout.write(f"Backup written and verified: {target}")
