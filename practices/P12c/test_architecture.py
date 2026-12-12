"""Architecture border tests for the P06 modular monolith."""
import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).parent / "hotel_booking"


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
            "hotel_booking.notifications.outbox",
            "hotel_booking.notifications.broker",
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


if __name__ == "__main__":
    unittest.main()
