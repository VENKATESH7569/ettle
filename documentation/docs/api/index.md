# Python API

ettle is used through its CLI (`ettle ... --json`) and its MCP server
(`ettle mcp`); the full command list is under
[How it works](../../../README.md#how-it-works) on the home page, and the agent
recipes are in [agent connectors](../../../docs/agent-connectors.md). The pages below are generated from
the docstrings in [`src/ettle`](https://github.com/darg-labs/ettle/tree/main/src/ettle)
for anyone reading or extending the code. Before 1.0 a minor version may change
the event format, the CLI or these modules.

| page | modules |
|---|---|
| [Core](core.md) | `ettle.model` (the lifecycle kinds), `ettle.fold` (log to state), `ettle.where`, `ettle.gates`, `ettle.policy`, `ettle.errors` |
| [Workspace](workspace.md) | `ettle.workspace`, `ettle.programme`, `ettle.snapshot`, `ettle.sync`, `ettle.work`, `ettle.ops` |
| [CLI and MCP server](cli-mcp.md) | `ettle.cli`, `ettle.mcp` |
| [Event stores](stores.md) | `ettle.store` (JSON Lines and grite backends) |
| [Source connectors](connectors.md) | `ettle.connectors` (docs, CSV, BOM, GitHub, other Darg Labs tools) |
| [Importers](importers.md) | `ettle.importers` (worldir, graith, haud, waremax) |
