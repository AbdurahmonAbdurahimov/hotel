"""Architecture border tests for the P06 modular monolith and P14 table ownership."""
from __future__ import annotations

import ast
import pathlib
import re
import unittest
from pathlib import Path

ROOT = pathlib.Path(__file__).parent / "hotel_booking"
SOURCE = Path(__file__).parent / "hotel_booking"
MODULE = SOURCE / "notifications"

# A table named after an SQL keyword: FROM, INTO, UPDATE or JOIN, in capitals as all the app's SQL is.
TABLE = re.compile(r"\b(?:FROM|INTO|UPDATE|JOIN)\s+([a-z_][a-z0-9_]*(?:\.[a-z_][a-z0-9_]*)?)")


def tables_in(file: Path) -> list[str]:
    return TABLE.findall(file.read_text(encoding="utf-8"))


def files(folder: Path) -> list[Path]:
    return sorted(folder.rglob("*.py"))


def owned_by_notifications(table: str) -> bool:
    return table.startswith("notifications.") or table == "emails"


def _imports_in(package_name: str) -> list[tuple[str, str]]:
    """Return (file, imported_module) pairs for every Python file in hotel_booking/<package_name>."""
    results: list[tuple[str, str]] = []
    pkg_dir = ROOT / package_name
    for path in sorted(pkg_dir.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        rel = str(path.relative_to(ROOT.parent))
        # Package parts for resolving relative imports, e.g. ["hotel_booking", "reservations"]
        pkg_parts = list(path.parent.relative_to(ROOT.parent).parts)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    results.append((rel, alias.name))
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    base_parts = pkg_parts[: len(pkg_parts) - (node.level - 1)]
                    prefix = ".".join(base_parts)
                    if node.module:
                        mod = f"{prefix}.{node.module}" if prefix else node.module
                        results.append((rel, mod))
                    else:
                        for alias in node.names:
                            results.append((rel, f"{prefix}.{alias.name}" if prefix else alias.name))
                elif node.module:
                    results.append((rel, node.module))
                    for alias in node.names:
                        results.append((rel, f"{node.module}.{alias.name}"))
    return results


class ArchitectureBorderTests(unittest.TestCase):
    def test_reservations_uses_only_public_contracts_of_other_modules(self):
        forbidden = (
            "hotel_booking.rooms.internal",
            "hotel_booking.payments.internal",
            "hotel_booking.notifications.internal",
            "hotel_booking.notifications.email_service",
        )
        violations = [
            f"{file} imports {mod}"
            for file, mod in _imports_in("reservations")
            if any(mod == f or mod.startswith(f + ".") for f in forbidden)
        ]
        self.assertEqual([], violations, f"Border violations: {violations}")

    def test_rooms_does_not_depend_on_any_other_module(self):
        forbidden = (
            "hotel_booking.reservations",
            "hotel_booking.payments",
            "hotel_booking.notifications",
        )
        violations = [
            f"{file} imports {mod}"
            for file, mod in _imports_in("rooms")
            if any(mod == f or mod.startswith(f + ".") for f in forbidden)
        ]
        self.assertEqual([], violations, f"Border violations: {violations}")

    def test_payments_and_notifications_do_not_depend_on_reservations(self):
        forbidden = ("hotel_booking.reservations",)
        violations = []
        for pkg in ("payments", "notifications"):
            for file, mod in _imports_in(pkg):
                if any(mod == f or mod.startswith(f + ".") for f in forbidden):
                    violations.append(f"{file} imports {mod}")
        self.assertEqual([], violations, f"Border violations: {violations}")


class TableOwnershipTests(unittest.TestCase):
    def test_only_notifications_touches_its_table(self) -> None:
        reaches = [
            f"{file.relative_to(SOURCE.parent).as_posix()} touches {table}"
            for file in files(SOURCE)
            if MODULE not in file.parents
            for table in tables_in(file)
            if owned_by_notifications(table)
        ]
        self.assertEqual([], reaches, "Only Notifications may touch notifications.emails")

    def test_notifications_touches_only_its_own_schema(self) -> None:
        reaches = [
            f"{file.relative_to(SOURCE.parent).as_posix()} touches {table}"
            for file in files(MODULE)
            for table in tables_in(file)
            if not table.startswith("notifications.")
        ]
        self.assertEqual([], reaches, "Notifications may touch only tables in the notifications schema")


if __name__ == "__main__":
    unittest.main()
