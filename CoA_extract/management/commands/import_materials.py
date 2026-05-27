from django.core.management.base import BaseCommand

from CoA_extract.services.startup import import_materials_from_excel


class Command(BaseCommand):
    help = "Import raw materials from an Excel file (.xlsx)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            type=str,
            help="Path to the Excel file that contains raw materials.",
        )

    def handle(self, *args, **options):
        file_path = options.get("file")

        if not file_path:
            file_path = input("Paste Excel file path (.xlsx): ").strip()
            file_path = file_path.strip('"').strip("'")

        result = import_materials_from_excel(file_path)
        if not result["ok"]:
            self.stderr.write(self.style.ERROR(result["error"]))
            return

        self.stdout.write(
            self.style.SUCCESS(
                "Import completed: "
                f"created={result['created']} | "
                f"updated={result['updated']} | "
                f"skipped={result['skipped']}"
            )
        )
