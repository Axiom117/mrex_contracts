# mrex_contracts

L0 contract layer (SSOT) for the M-REx microkernel architecture. **No algorithms and no runtime
logic live here** — only language-neutral definitions plus validation.

`contracts/` is consumed two ways: mounted into the superproject as a Git submodule at
`contracts/`, and installed as an editable local Python package (`mrex-contracts`) so every module
can `from mrex_contracts import ...` instead of hardcoding `../../contracts`.

## Contracts

| Contract | Boundary | File |
| --- | --- | --- |
| `PluginManifest` | plugin ↔ L1 microkernel | `schemas/manifest.schema.json` (v0.1.0) |

Pipeline DTOs (`Pose6D`, `TrajectoryPoint`, `AssemblySpec`, `EvalReport`, …) are not defined yet;
they arrive with the microkernel rebuild.

## Plugin manifest

Every plugin — or its external adapter — carries a `manifest.yaml` that the microkernel scans from
`adapters/*/manifest.yaml` and `modules/*/manifest.yaml`. It is the only thing the kernel reads
before touching a plugin, so it declares everything needed to load and route it.

| Field | Meaning |
| --- | --- |
| `plugin_id` | Dotted lowercase id (`hal.microsupport`), globally unique. Target of instance-level `requires`, key in logs and run snapshots. |
| `domain` | `synthesis` (offline design) or `execution` (online control). The split keeps compute jitter away from the real-time loop. |
| `runtime` | How the plugin is materialised — see below. |
| `contract_version` | L0 version the plugin was built against; arbitrated against `VERSION` on load. |
| `entry` | `module.path:Symbol` for Python runtimes; an `.m` entry for `matlab_headless`. |
| `provides[]` | `interface` (closed set of SPIs), optional `capability`, optional `priority`. |
| `requires[]` | Dependency edges for the load DAG. |
| `python_venv` | Optional interpreter override for Python runtimes. |
| `config_schema` | Relative path to the plugin's own config JSON Schema. |

### Runtime and interpreter

| `runtime` | Behaviour |
| --- | --- |
| `python_inproc` | Loaded into the kernel process via `importlib`. |
| `python_adapter` | Runs as a Python process alongside the kernel. |
| `matlab_headless` | Headless MATLAB worker, with `MREX_CONTRACTS_DIR` injected. |

For both Python runtimes, `python_venv` selects the interpreter:

- **present** — the kernel launches the plugin as an isolated subprocess using exactly that
  interpreter (vendor SDKs, conflicting dependencies). Relative paths resolve against the
  superproject root.
- **omitted** — the kernel falls back to its own interpreter: in-process `importlib`, or a
  same-environment subprocess. This is the normal choice for dependency-free plugins such as a mock.

`python_venv` is ignored by `matlab_headless`.

### Provider arbitration

`provides[].priority` ranks competing providers of one interface: higher wins, default `50`, range
`1..1000`. Real hardware sits above its simulator (`100` vs `10`) so that a failed handshake faults
the primary and activates the next provider — the basis of offline rehearsal and hardware-free CI.

### Dependencies

`requires` mixes two forms, told apart by the `I`-prefix convention (`I*` names an abstract
interface, anything else is a concrete entity):

- `I<Name>` — "any provider of this capability", satisfied by arbitration;
- `<dotted.plugin_id>` — "this specific plugin".

The union of these edges must be acyclic.

### Versioning

The whole layer has one global version in `VERSION` (semver); it is the base for
`contract_version` arbitration. `MAJOR` mismatch fails fast, a plugin `MINOR` newer than the base
is blocked, and `PATCH` is transparent. Pipeline documents — when they return — carry their own
`meta.schema_version` instead.

### Scope

The schema pins structure and closed sets only. SemVer arbitration, DAG cycle detection and
priority arbitration are L1 kernel behaviour and stay out of this contract.

## Layout

```
mrex_contracts/
├── VERSION                                  # global L0 version (SemVer)
├── schemas/
│   └── manifest.schema.json                 # plugin ↔ L1 microkernel
├── examples/
│   ├── manifest.hal_microsupport.example.yaml           # python_adapter, priority 100
│   ├── manifest.hal_mock_simulator.example.yaml         # python_inproc, priority 10
│   └── manifest.synthesis_kinematic_engine.example.yaml # matlab_headless, synthesis
├── tests/
│   └── test_manifest_schema.py
└── README.md
```

Schemas are **self-contained** (shared primitives inlined in `$defs`) so each contract validates in
isolation. Documents may be JSON or YAML; schemas validate the parsed object.

## Status

- `PluginManifest` v0.1.0 — draft.
- Python (pydantic) model bindings planned; the JSON Schema is authoritative.

## Tests

```bash
uv run --no-project --with pytest --with jsonschema --with pyyaml pytest -q
```

## Related repos

- Superproject: `mrex`
- Plugins: `mrex_type_synthesis`, `mrex_modularization`, `mrex_symbolic_kinematics`,
  `mrex_generative`, `mrex_path_planner`, `mrex_vision`, `mrex_microsupport_controller`
