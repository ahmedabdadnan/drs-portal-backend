from pathlib import Path
import re

from django.core.management.base import BaseCommand

from apps.users.models import Permission


CODE_PATTERN = re.compile(r'permission_code\s*=\s*"([^"]+)"')


class Command(BaseCommand):
    help = "Checks permission codes referenced in API views against catalog."

    def add_arguments(self, parser):
        parser.add_argument(
            "--strict-orphans",
            action="store_true",
            help="Fail when catalog contains orphan permission codes for referenced modules.",
        )

    def handle(self, *args, **options):
        base_dir = Path(__file__).resolve().parents[4]
        apps_dir = base_dir / "apps"
        python_files = [*apps_dir.rglob("views.py"), *apps_dir.rglob("api/views.py")]

        referenced_codes = set()
        for path in python_files:
            try:
                content = path.read_text(encoding="utf-8")
            except OSError:
                continue
            referenced_codes.update(CODE_PATTERN.findall(content))

        catalog_codes = set(Permission.objects.values_list("code", flat=True))
        missing = sorted(referenced_codes - catalog_codes)
        catalog_by_module = {
            code
            for code in catalog_codes
            if "." in code and code.split(".", 1)[0] in {ref.split(".", 1)[0] for ref in referenced_codes}
        }
        orphans = sorted(catalog_by_module - referenced_codes)

        if missing:
            self.stdout.write(self.style.ERROR("Missing catalog permissions:"))
            for code in missing:
                self.stdout.write(f"  - {code}")

        if orphans:
            self.stdout.write(self.style.WARNING("Catalog permissions not referenced by view permission_code:"))
            for code in orphans:
                self.stdout.write(f"  - {code}")

        if not missing:
            self.stdout.write(self.style.SUCCESS("All referenced permission codes exist in catalog."))

        strict_orphans = bool(options.get("strict_orphans"))
        if strict_orphans and orphans:
            raise SystemExit(1)
        if missing:
            raise SystemExit(1)

