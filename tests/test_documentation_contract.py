"""Keep user-facing tool claims synchronized with the live MCP registries."""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from mcp_ltspice.server import mcp as ltspice_mcp
from mcp_qucs_s.server import mcp as qucs_mcp
from mcp_rf_analysis.server import mcp as rf_mcp

ROOT = Path(__file__).resolve().parents[1]
DISTRIBUTION = "mcp-ltspice-qucs"
PYPI_PROJECT_URL = f"https://pypi.org/project/{DISTRIBUTION}/"
PYPI_BADGE = f"[![PyPI](https://img.shields.io/pypi/v/{DISTRIBUTION}.svg)]({PYPI_PROJECT_URL})"
PIP_INSTALL = f"pip install {DISTRIBUTION}"
PACKAGE_READMES = [
    ROOT / "packages" / "rf-mcp-common" / "README.md",
    ROOT / "packages" / "mcp-rf-analysis" / "README.md",
    ROOT / "packages" / "mcp-ltspice" / "README.md",
    ROOT / "packages" / "mcp-qucs-s" / "README.md",
]
SEPARATE_PIP_INSTALLS = (
    "pip install rf-mcp-common",
    "pip install mcp-rf-analysis",
    "pip install mcp-ltspice",
    "pip install mcp-qucs-s",
)


def _primary_count(mcp: Any) -> int:
    return sum("." not in tool.name for tool in asyncio.run(mcp.list_tools()))


def _json_after(text: str, marker: str) -> dict[str, Any]:
    match = re.search(
        rf"{re.escape(marker)}.*?```json\n(.*?)\n```",
        text,
        flags=re.DOTALL,
    )
    assert match is not None, f"no JSON example found after {marker!r}"
    parsed = json.loads(match.group(1))
    assert isinstance(parsed, dict)
    return parsed


def test_documented_primary_tool_counts_match_live_servers() -> None:
    counts = {
        "mcp-ltspice": _primary_count(ltspice_mcp),
        "mcp-qucs-s": _primary_count(qucs_mcp),
        "mcp-rf-analysis": _primary_count(rf_mcp),
    }
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    docs_index = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")

    for server, count in counts.items():
        assert re.search(rf"\*\*`{re.escape(server)}`\*\*\s+\|\s+{count}\s+\|", readme)
        assert re.search(rf"\[`{re.escape(server)}`\].*?\|\s*{count}\s*\|", docs_index)


def test_usage_json_examples_match_live_tool_schemas() -> None:
    usage = (ROOT / "docs" / "usage.md").read_text(encoding="utf-8")
    tools = {tool.name: tool for tool in asyncio.run(ltspice_mcp.list_tools())}

    examples = {
        "synthesize_lc_filter": _json_after(usage, "calls `synthesize_lc_filter`"),
        "substitute_real_components": _json_after(usage, "calls `substitute_real_components`"),
        "evaluate_filter_spec": _json_after(usage, "calls `evaluate_filter_spec`"),
    }
    for name, example in examples.items():
        schema = tools[name].parameters
        properties = set(schema["properties"])
        required = set(schema.get("required", []))
        assert set(example) <= properties, f"{name} example has unknown arguments"
        assert required <= set(example), f"{name} example omits required arguments"


def test_readme_headline_workflow_names_are_registered_tools() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    workflow_table = readme.split("## What it solves", 1)[1].split("Five worked examples", 1)[0]
    documented = set(re.findall(r"`([a-z][a-z0-9_.]+)`", workflow_table))
    registered = {
        tool.name
        for mcp in (ltspice_mcp, qucs_mcp, rf_mcp)
        for tool in asyncio.run(mcp.list_tools())
    }
    assert documented <= registered, f"unknown headline tools: {sorted(documented - registered)}"


def test_generated_tool_catalog_is_current() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/gen_tool_catalog.py", "--check"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr or result.stdout


def test_generated_backend_matrix_is_current() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/gen_backend_matrix.py", "--check"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr or result.stdout


def test_current_guides_do_not_restore_known_stale_claims() -> None:
    paths = [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "ARCHITECTURE.md",
        ROOT / "docs" / "index.md",
        ROOT / "docs" / "getting-started.md",
        ROOT / "docs" / "installation.md",
        ROOT / "docs" / "suite-architecture.md",
        ROOT / "docs" / "usage.md",
        ROOT / "packages" / "mcp-ltspice" / "README.md",
        ROOT / "packages" / "mcp-qucs-s" / "README.md",
        ROOT / "packages" / "mcp-rf-analysis" / "README.md",
        ROOT / "packages" / "rf-mcp-common" / "README.md",
    ]
    text = "\n".join(path.read_text(encoding="utf-8") for path in paths)
    stale = [
        "876 passing tests",
        "~180 tests",
        "examples/halow_lpf/design.py",
        "synthesize_sallen_key_lpf",
        "microstrip_synth",
        'error("not yet implemented")',
        "The three servers don't import each other",
        "replaces ideal `L`/`C` with vendor SPICE subcircuits",
        "uv workspace with four packages",
    ]
    for claim in stale:
        assert claim not in text
    for command in SEPARATE_PIP_INSTALLS:
        assert not re.search(rf"{re.escape(command)}(?![\w-])", text), command


def test_root_and_package_readmes_document_pypi_install() -> None:
    readmes = [ROOT / "README.md", *PACKAGE_READMES]
    for path in readmes:
        text = path.read_text(encoding="utf-8")
        assert PIP_INSTALL in text, path
        assert PYPI_BADGE in text, path


def test_install_guides_document_pypi_install() -> None:
    for path in (
        ROOT / "docs" / "installation.md",
        ROOT / "docs" / "getting-started.md",
        ROOT / "docs" / "index.md",
    ):
        text = path.read_text(encoding="utf-8")
        assert PIP_INSTALL in text, path
        for command in SEPARATE_PIP_INSTALLS:
            assert not re.search(rf"{re.escape(command)}(?![\w-])", text), (path, command)


def test_readme_releasing_section_covers_tag_validation_publish() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("## Releasing", 1)[1].split("\n## ", 1)[0]
    lowered = section.lower()
    assert "v<version>" in section or "v0.6.2" in section or "`v" in section
    assert "release-validation" in lowered or "validation" in lowered
    assert "trusted publishing" in lowered
    assert DISTRIBUTION in section


def test_release_workflow_uses_trusted_publishing() -> None:
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "pypa/gh-action-pypi-publish" in workflow
    assert "id-token: write" in workflow
    assert "name: pypi" in workflow
    assert PYPI_PROJECT_URL in workflow
    assert "Trusted publishing" in workflow
    assert workflow.count("uses: pypa/gh-action-pypi-publish") == 1


def _urlopen(url: str):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "mcp-ltspice-qucs-docs-contract (+https://github.com/RFingAdam/mcp-ltspice-qucs)"
            )
        },
        method="GET",
    )
    return urllib.request.urlopen(request, timeout=20)


def test_published_pypi_project_and_badge_resolve() -> None:
    try:
        with _urlopen(f"https://pypi.org/pypi/{DISTRIBUTION}/json") as response:
            payload = json.load(response)
        with _urlopen(PYPI_PROJECT_URL) as project:
            assert project.status == 200
        with _urlopen(f"https://img.shields.io/pypi/v/{DISTRIBUTION}.svg") as badge:
            assert badge.status == 200
            badge_body = badge.read()
    except (TimeoutError, urllib.error.URLError) as exc:
        pytest.skip(f"PyPI or shields.io unreachable: {exc}")

    assert payload["info"]["name"] == DISTRIBUTION
    assert "0.6.2" in payload["releases"]
    assert b"pypi" in badge_body.lower() or b"0.6" in badge_body
