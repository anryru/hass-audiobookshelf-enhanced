"""Guard against imports that only work under one installation directory name."""

import ast
from pathlib import Path

COMPONENT = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "audiobookshelf_enhanced"
)


def test_component_uses_relative_self_imports() -> None:
    """HACS installs to custom_components/<manifest domain>, which has a hyphen."""
    offenders: list[str] = []
    for path in COMPONENT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.level == 0
                and node.module
                and node.module.startswith("custom_components.")
            ):
                offenders.append(f"{path.name}:{node.lineno}: {node.module}")
            if isinstance(node, ast.Import):
                offenders.extend(
                    f"{path.name}:{node.lineno}: {alias.name}"
                    for alias in node.names
                    if alias.name.startswith("custom_components.")
                )

    assert offenders == []
