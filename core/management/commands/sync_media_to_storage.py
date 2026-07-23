from pathlib import Path

from django.conf import settings
from django.core.files.base import File
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Upload existing local media files from MEDIA_ROOT to the configured Django storage."

    def add_arguments(self, parser):
        parser.add_argument(
            "--prefix",
            default="",
            help="Optional relative prefix inside MEDIA_ROOT to sync, for example 'home/' or 'home/slides/'.",
        )
        parser.add_argument(
            "--skip-existing",
            action="store_true",
            help="Skip files that already exist in the target storage.",
        )

    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)
        prefix = (options.get("prefix") or "").strip().strip("/\\")
        skip_existing = bool(options.get("skip_existing"))

        if not media_root.exists():
            raise CommandError(f"MEDIA_ROOT does not exist: {media_root}")

        source_root = media_root / prefix if prefix else media_root
        if not source_root.exists():
            raise CommandError(f"Requested prefix does not exist in MEDIA_ROOT: {source_root}")

        self.stdout.write(self.style.NOTICE(f"Syncing media files from: {source_root}"))
        self.stdout.write(self.style.NOTICE(f"Target storage: {default_storage.__class__.__module__}.{default_storage.__class__.__name__}"))

        uploaded_count = 0
        skipped_count = 0

        for file_path in sorted(path for path in source_root.rglob("*") if path.is_file()):
            relative_name = file_path.relative_to(media_root).as_posix()

            if skip_existing and default_storage.exists(relative_name):
                skipped_count += 1
                self.stdout.write(f"Skipped existing: {relative_name}")
                continue

            with file_path.open("rb") as file_handle:
                saved_name = default_storage.save(relative_name, File(file_handle))
                uploaded_count += 1
                self.stdout.write(self.style.SUCCESS(f"Uploaded: {saved_name}"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Media sync complete. Uploaded {uploaded_count} file(s), skipped {skipped_count} file(s)."
            )
        )

