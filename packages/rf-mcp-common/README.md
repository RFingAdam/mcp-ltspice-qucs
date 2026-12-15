# rf-mcp-common

[![PyPI](https://img.shields.io/pypi/v/mcp-ltspice-qucs.svg)](https://pypi.org/project/mcp-ltspice-qucs/)

Shared contracts for the [mcp-ltspice-qucs](https://github.com/RFingAdam/mcp-ltspice-qucs) suite. Tiny
module that the three MCP servers depend on so the cross-tool interop
surface is defined exactly once.

## Install

This module ships in the `mcp-ltspice-qucs` distribution:

```bash
pip install mcp-ltspice-qucs
```

Then `import rf_mcp_common`. It is not published as a separate PyPI project.

## What's here

- **`Envelope`**: pydantic model for the structured response every MCP
  tool returns: `{status, data, warnings, metadata}`.
- **`touchstone`**: Hz-strict Touchstone reader/writer wrapping
  `skrf.Network`. Internal frequency unit is always Hz; display-friendly
  units belong in tool responses, not on the wire.
- **`ecomp`**: E24/E96/E192 series snap helpers for component value
  realization.
- **`logging`**: JSON structured logger with a per-tool-call timing
  context manager.

This package is **not** an MCP server. It only ships data models and
helpers.
