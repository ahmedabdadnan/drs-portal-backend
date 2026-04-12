from __future__ import annotations

import ast
import re
from pathlib import Path

from django.core.management.base import BaseCommand
from django.urls import URLPattern, URLResolver, get_resolver

from apps.users.models import Permission


PERMISSION_CODE_PATTERN = re.compile(r'permission_code\s*=\s*"([^"]+)"')
DOC_ENDPOINT_PATTERN = re.compile(r"(/api/v1/[A-Za-z0-9_./<>-]*\*?)")
DOC_PERMISSION_PATTERN = re.compile(r"`([a-z0-9_]+\.[a-z0-9_]+\.[a-z0-9_]+)`")


def _normalize_route(route: str) -> str:
    normalized = route.strip()
    normalized = normalized.replace("\\/", "/")
    normalized = normalized.replace("^", "").replace("$", "")
    normalized = re.sub(r"\(\?:\\\.\(\?P<format>[^)]+\)\)\?", "", normalized)
    normalized = re.sub(r"\(\?P<[^>]+>[^)]+\)", "*", normalized)
    normalized = re.sub(r"\[\^/]\+", "*", normalized)
    normalized = re.sub(r"<[^>]+>", "*", normalized)
    normalized = normalized.replace("?.*", "").replace("?", "")
    normalized = normalized.replace("\\.", ".")
    normalized = normalized.replace(".*/", "*/")
    normalized = re.sub(r"\*\.?\*?", "*", normalized)
    normalized = re.sub(r"/{2,}", "/", normalized)
    normalized = normalized.strip("/")
    return f"/{normalized}/" if normalized else "/"


def _iter_patterns(patterns, prefix: str = ""):
    for pattern in patterns:
        if isinstance(pattern, URLPattern):
            yield _normalize_route(prefix + str(pattern.pattern))
        elif isinstance(pattern, URLResolver):
            next_prefix = prefix + str(pattern.pattern)
            yield from _iter_patterns(pattern.url_patterns, next_prefix)


class _PermissionClassVisitor(ast.NodeVisitor):
    def __init__(self):
        self.violations: list[str] = []

    @staticmethod
    def _contains_has_code_permission(node: ast.AST) -> bool:
        names = []
        for child in ast.walk(node):
            if isinstance(child, ast.Name):
                names.append(child.id)
            elif isinstance(child, ast.Attribute):
                names.append(child.attr)
        return "HasCodePermission" in names

    def visit_ClassDef(self, node: ast.ClassDef):
        has_code_permission = False
        has_permission_code = False
        for stmt in node.body:
            if isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name) and target.id == "permission_classes":
                        has_code_permission = self._contains_has_code_permission(stmt.value)
                    if isinstance(target, ast.Name) and target.id == "permission_code":
                        has_permission_code = True
        if has_code_permission and not has_permission_code:
            self.violations.append(node.name)
        self.generic_visit(node)


class Command(BaseCommand):
    help = (
        "Strict RBAC compliance sweep:\n"
        "1) HasCodePermission classes must define permission_code\n"
        "2) /api/v1 endpoints must exist in role matrix docs\n"
        "3) matrix permission codes must exist in seeded Permission catalog"
    )

    def handle(self, *args, **options):
        base_dir = Path(__file__).resolve().parents[4]
        apps_dir = base_dir / "apps"

        failures = []

        # 1) HasCodePermission without permission_code
        view_files = [*apps_dir.rglob("views.py"), *apps_dir.rglob("api/views.py")]
        class_violations: list[str] = []
        for file_path in view_files:
            try:
                tree = ast.parse(file_path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                failures.append(f"Cannot parse {file_path}: {exc}")
                continue
            visitor = _PermissionClassVisitor()
            visitor.visit(tree)
            for class_name in visitor.violations:
                class_violations.append(f"{file_path.relative_to(base_dir)}::{class_name}")
        if class_violations:
            failures.append("Classes using HasCodePermission without permission_code:\n  - " + "\n  - ".join(sorted(class_violations)))

        # 2) endpoint coverage in matrix docs
        matrix_en = base_dir / "AI-Portal" / "Users App" / "Role Permission Matrix (EN).md"
        matrix_ar = base_dir / "AI-Portal" / "Users App" / "Role Permission Matrix (AR).md"
        if not matrix_en.exists() or not matrix_ar.exists():
            failures.append("Role permission matrix files are missing (EN/AR).")
            documented_prefixes = set()
        else:
            documented_prefixes = set()
            for doc in (matrix_en, matrix_ar):
                content = doc.read_text(encoding="utf-8")
                for endpoint in DOC_ENDPOINT_PATTERN.findall(content):
                    prefix = endpoint.replace("*", "").rstrip("/")
                    documented_prefixes.add(prefix)

        all_api_endpoints = {
            route.rstrip("/")
            for route in _iter_patterns(get_resolver().url_patterns)
            if route.startswith("/api/v1/")
        }
        all_api_endpoints = {
            endpoint
            for endpoint in all_api_endpoints
            if all(token not in endpoint for token in ("(?", "[", "]", "{", "}", "|"))
        }
        all_api_endpoints = {
            endpoint
            for endpoint in all_api_endpoints
            if endpoint not in {"/api/v1", "/api/v1/users", "/api/v1/companies", "/api/v1/projects", "/api/v1/departments"}
        }
        all_api_endpoints = {
            endpoint
            for endpoint in all_api_endpoints
            if endpoint not in {"/api/v1/users/*", "/api/v1/companies/*", "/api/v1/projects/*", "/api/v1/departments/*"}
        }
        missing_endpoints = sorted(
            endpoint
            for endpoint in all_api_endpoints
            if not any(endpoint.startswith(prefix) for prefix in documented_prefixes)
        )
        if missing_endpoints:
            failures.append(
                "Endpoints missing from role matrix docs:\n  - " + "\n  - ".join(missing_endpoints[:200])
            )

        # 3) matrix permission codes in catalog
        matrix_permission_codes = set()
        if matrix_en.exists():
            matrix_permission_codes.update(DOC_PERMISSION_PATTERN.findall(matrix_en.read_text(encoding="utf-8")))
        catalog_codes = set(Permission.objects.values_list("code", flat=True))
        missing_matrix_codes = sorted(matrix_permission_codes - catalog_codes)
        if missing_matrix_codes:
            failures.append(
                "Permission codes referenced in role matrix but missing in catalog:\n  - "
                + "\n  - ".join(missing_matrix_codes)
            )

        if failures:
            self.stdout.write(self.style.ERROR("RBAC compliance sweep failed:"))
            for item in failures:
                self.stdout.write(self.style.ERROR(f"\n{item}\n"))
            raise SystemExit(1)

        self.stdout.write(self.style.SUCCESS("RBAC compliance sweep passed."))

