# mrex_contracts

Shared data contracts for the M-REx **Ta*** generation pipeline** (thesis chapter III): the schemas and DTOs that cross module boundaries. **No algorithms live here** — only data contracts, conventions, and validation.

## Role

```
data source ──TaskDescriptor──▶ A+B (mrex_type_synthesis) ──Topology──▶ C (mrex_modularization)
                                                                        │
                                            ┌─────MechanismDescription──┘
                                            ▼
                                   D (mrex_generative) ──Evaluation──▶ loop-back
                       A+B ──TaskRequirement────────────────────────▶ D
                       C   ──MechanismDescription──────────────────▶ IV (symbolic kinematics)
```

Each stage is an independent module (separate repo). They communicate **only** through the contracts defined here, so any module can be swapped or versioned without touching the others.

## Contracts

| Contract | Boundary | File |
| --- | --- | --- |
| `TaskDescriptor` | data source ↔ A+B | `schemas/task_descriptor.schema.json` (v0.2.0) |
| `TaskRequirement` | A+B (+ → D) | `schemas/task_requirement.schema.json` (v0.1.0) |
| `Topology` | A+B → C | `schemas/topology.schema.json` (v0.2.0) |
| `MechanismDescription` | C → D / IV | `schemas/mechanism_description.schema.json` (v0.1.0) |
| `Evaluation` | D | `schemas/evaluation.schema.json` (v0.1.0) |

`MechanismDescription` **is** the symbolic-kinematics description document (YAML) that chapter IV consumes: C's output = IV's input, no transform. It is provisional until the IV-chapter DSL is formally specified.

## Plugin manifest

| Contract | Boundary | File |
| --- | --- | --- |
| `PluginManifest` | plugin ↔ L1 microkernel | `schemas/manifest.schema.json` (v0.1.0) |

Every plugin (or its external adapter) carries a `manifest.yaml` that the microkernel scans from
`adapters/*/manifest.yaml` and `modules/*/manifest.yaml`. It is the only thing read before a plugin
is touched, so it fully declares:

- `provides` — which **SPI** the plugin offers (`IManipulatorDriver` / `IEndEffectorDriver` /
  `IKinematicModel`) plus a `priority`; several providers of one interface are resolved by
  priority, and a failing high-priority driver falls back to the next one (real hardware 100 →
  mock 10).
- `requires` — the dependency DAG. `I<Name>` means "any provider of this capability"; a dotted id
  means "this specific plugin". The set must be acyclic.
- `runtime` — `python_inproc` | `python_adapter` (isolated, needs `python_venv`) |
  `matlab_headless`.
- `contract_version` — the L0 version the plugin was built against, arbitrated against `VERSION`
  (MAJOR mismatch fails fast; plugin MINOR newer than base is blocked; PATCH is transparent).

Semantic checks (SemVer arbitration, cycle detection, priority arbitration) belong to the L1
kernel, not to this schema; the schema only pins structure and closed sets.

## Layout

```
mrex_contracts/
├── VERSION                                   # global L0 contract version (SemVer)
├── schemas/                                  # JSON Schema documents (source of truth)
│   ├── task_descriptor.schema.json           # data source → A+B
│   ├── task_requirement.schema.json          # {S}/{W} + metrics
│   ├── topology.schema.json                  # B → C
│   ├── mechanism_description.schema.json     # C → D / IV (symbolic kinematics YAML)
│   ├── evaluation.schema.json                # Φ result
│   └── manifest.schema.json                  # plugin ↔ L1 microkernel
├── examples/
│   ├── topology.example.yaml
│   ├── mechanism_description.example.yaml
│   └── manifest.*.example.yaml               # one per runtime / priority tier
├── tests/
│   └── test_manifest_schema.py               # schema shape + invariants
├── docs/
│   └── conventions.md                        # units / frames / screw ordering / versioning
└── README.md
```

Schemas are **self-contained** (shared primitives are inlined in `$defs`) so any single contract validates in isolation. Documents may be JSON or YAML; schemas validate the parsed object.

Conventions (units, pose, screw ordering, ids, versioning) are authoritative in [`docs/conventions.md`](docs/conventions.md).

## Status

- `TaskDescriptor` v0.2.0 — stable draft.
- `Topology` v0.2.0 — draft; extended to accept the concrete `mrex_type_synthesis` emitter (see below).
- `PluginManifest` v0.1.0 — draft; `VERSION` introduced at `0.1.0` as the base for `contract_version` arbitration.
- Other contracts v0.1.0 — **drafts**; `MechanismDescription` pending IV-chapter ratification.
- Python (pydantic) model bindings planned; the JSON Schemas are authoritative.

## Tests

```bash
uv run --no-project --with pytest --with jsonschema --with pyyaml pytest -q
```

## Topology shape (v0.2.0)

`Topology` v0.2.0 is a **superset** of v0.1.0: every v0.1.0 document stays valid, and the concrete
emitter in `mrex_type_synthesis` (`out/topology.json`, milestone D6, 2026-10-10) validates too. The
relaxations, in one place:

- `meta` is **optional** (was required) — producers SHOULD still emit `schema_version` / `topology_id`.
- `screw_system.convention` is now allowed (`linear-first` / `murray-linear-first`).
- A joint declares its type as `kind` (contract) **or** `type` (type-synthesis alias); at least one is required.
- A joint `axis` may be a **3-vector** unit direction (emitter) or a **6-vector** unit screw (contract).
- Joint `from` / `to` are **optional** (derivable from `limbs` / `closed_loops`).
- `closed_loops[]` may give its joint ids as `joints` (contract) **or** a node+joint cycle as `path` (emitter).

`examples/topology_type_synthesis_5dof.yaml` locks the emitter shape; `examples/topology.example.yaml`
and the two `mrex_modularization` examples lock the contract shape.

## Open items

Recorded here because consumers already code against the drafts.

1. **`MechanismDescription` vs the IV-chapter DSL port vocabulary.** This contract names module
   ports `+x` / `-x` / `+y` / `-y` / `+z` / `-z`; the symbolic DSL names them `faceXPlus` …
   `faceZMinus`. `mrex_modularization` emits both from one wiring (table
   `mapping.describe.DSL_TO_CONTRACT_PORT`), but one of the two vocabularies has to move before
   `MechanismDescription` is ratified.
2. **No module `type` value for `Pin` / `Adaptor` / `Manipulator`.** The example exercises only
   `base` / `frame` / `joint` / `tool` (plus `custom`). C emits `custom` with a `MREX-*` `model`
   id until the vocabulary grows.
3. **Producers are not yet writing contract documents everywhere.** `mrex_type_synthesis` now
   emits a contract-shaped `Topology` (`out/topology.json`, milestone D6, 2026-10-10) that
   validates against `topology` v0.2.0; it does not yet emit the recommended `meta` block
   (`schema_version` / `topology_id`), so C still uses hand-written example topologies until it
   consumes the real file (its milestone M7). Nothing yet emits a real `Evaluation` from an
   end-to-end run.

## References

- Vault: `3. Task Driven Type Synthesis/1. Task Recognition and Motion Primitives Retrieval/3. TaskDescriptor 数据接口规范` (v0.2.0)

## Related repos

- A+B: `mrex_type_synthesis`
- Data source: `M-REx_Perception`
- C: `mrex_modularization` — topology → module assembly → `MechanismDescription` (exists since 2026-10-10)
- D / orchestrator: `mrex_generative` (planned; the Φ score currently lives in `mrex_modularization`)
- IV: `mrex_symbolic_kinematics`
