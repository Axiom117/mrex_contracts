# Conventions

Shared conventions for every contract in this repo. When a contract and this file disagree, this file is authoritative unless the contract states otherwise.

## 1. Pipeline and boundaries

```
data source ──TaskDescriptor──▶ A+B (mrex_type_synthesis) ──Topology──▶ C (mrex_modularization)
                                                                        │
                                            ┌─────MechanismDescription──┘
                                            ▼
                                   D (mrex_generative) ──Evaluation──▶ loop-back
                       A+B ──TaskRequirement────────────────────────▶ D
                       C   ──MechanismDescription──────────────────▶ IV (symbolic kinematics)
```

| Contract | Produced by | Consumed by | File |
| --- | --- | --- | --- |
| `TaskDescriptor` | data sources (sim / vision / demo) | A+B | `task_descriptor.schema.json` |
| `TaskRequirement` | A+B | A+B (internal), D | `task_requirement.schema.json` |
| `Topology` | A+B | C | `topology.schema.json` |
| `MechanismDescription` | C | D, IV | `mechanism_description.schema.json` |
| `Evaluation` | D | orchestrator | `evaluation.schema.json` |

## 2. Units (default, overridable per document)

| Quantity | Default |
| --- | --- |
| length | `mm` |
| angle | `rad` |
| time | `s` |
| force | `mN` |
| torque | `Nmm` |

Every value is expressed in these units unless the document declares otherwise.

## 3. Frames and poses

- A pose is a 4x4 homogeneous transform, serialized as 16 numbers **row-major**.
- Convention: `p_parent = T * p_child` — `T` maps a point in the child frame to the parent frame.
- Handedness: right-handed.
- The world frame of a mechanism is its base frame. Forward kinematics propagates **tool-rooted** (from the end-effector outward), per the IV-chapter design.

## 4. Screws: twists and wrenches

Screw 6-vectors use the **linear-first** (Murray / MLS) ordering:

- twist `xi = [v; w]` = `[vx, vy, vz, wx, wy, wz]` (linear part first)
- wrench = `[f; m]` = `[fx, fy, fz, mx, my, mz]` (force first)

The numerical toolchain (`NxRLab/ModernRobotics`) uses the **angular/moment-first** ordering (`V = [w; v]`, `F = [m; f]`). Convert by **swapping the two 3-vectors** at the toolchain boundary. Documents record the ordering in `provenance.convention` (e.g. `murray-linear-first`).

Joint axes:

- revolute / cylindrical / helical: a unit twist (linear-first) plus a `point` on the axis.
- prismatic: `v` is the unit direction, `w = 0`.
- rigid / locked: zero 6-vector, angular part zero.

`Topology` also accepts a **3-vector unit direction** for `joints[].axis` (the
`mrex_type_synthesis` emitter form: a bare axis direction plus, for revolute joints, a `point`),
in addition to the 6-vector unit screw. Consumers that need a screw expand the 3-vector to
`[0; s]` (prismatic) or `[p x s; s]` (revolute, with the joint `point`). See §8.

## 5. Identifiers

- All ids are **strings**, unique within their document.
- `TaskDescriptor.meta.task_id` is the task handle propagated through the pipeline; each contract references its upstream via `*_ref` / `source_descriptor` fields.

## 6. Serialization and versioning

- Documents may be **JSON or YAML**; schemas validate the parsed object, so both are equivalent.
- `meta.schema_version` is semver (e.g. `0.1.0`). Additive optional fields bump minor; breaking changes bump major.
- Each schema's `$id` is `urn:mrex:contracts:<name>:<version>`.
- Schemas are **self-contained** (shared primitives are inlined in `$defs`) so any single contract can be validated in isolation.
- The whole L0 layer has one global version in `VERSION` (semver). Pipeline documents record their
  own `meta.schema_version`; a plugin manifest records `contract_version` instead — the L0 version
  the plugin was built and tested against — and that value is arbitrated against `VERSION` on load.

## 7. Status

All contracts except `TaskDescriptor` (v0.2.0) and `Topology` (v0.2.0) are **v0.1.0 drafts**.
`MechanismDescription` is provisional until the chapter-IV symbolic-kinematics DSL is formally
specified.

## 8. Topology shape variants (v0.2.0)

`Topology` v0.2.0 is a superset of v0.1.0 so that both the contract form and the concrete
`mrex_type_synthesis` emitter (`out/topology.json`) validate:

| Field | Contract form | Emitter form (accepted) |
| --- | --- | --- |
| `meta` | required | optional (SHOULD be emitted) |
| `screw_system.convention` | absent | `linear-first` |
| joint type | `kind` | `type` (alias) |
| joint `axis` | 6-vector unit screw | 3-vector unit direction |
| joint `from` / `to` | required | optional (derivable) |
| `closed_loops[]` | `joints` (joint ids) | `path` (node+joint cycle) |

When both forms can express the same thing, prefer the contract form; the emitter form is accepted
for drop-in compatibility and is expected to converge as producers mature (see README open items).

## 9. Plugin manifest

`manifest.schema.json` is the descriptor the L1 microkernel reads from `adapters/*/manifest.yaml`
and `modules/*/manifest.yaml`. It is the one contract that is *not* a pipeline document: it carries
no `meta.schema_version` (its versioning axis is `contract_version`, see §6).

- **`plugin_id`** is dotted lowercase (`hal.microsupport`), at least two segments, globally unique.
  It is the target of instance-level `requires` entries and the key in logs and run snapshots.
- **`provides[].interface`** is a **closed set** mirroring `contracts/spi/`. Adding an SPI is a
  MINOR bump; removing or renaming one is MAJOR. `IPlugin` is implemented by every plugin and is
  never *provided*, so it is not in the set.
- **`provides[].priority`** ranks providers of the same interface: higher wins, default `50`,
  range `1..1000`. Real hardware sits above its simulator (e.g. `100` vs `10`) so that a failed
  handshake degrades by faulting the primary and activating the next provider.
- **`requires`** mixes two forms, told apart by the `I`-prefix convention (`I*` names an abstract
  interface, everything else is a concrete entity):
  `I<Name>` = "any provider of this capability" (satisfied by arbitration),
  `<dotted.id>` = "this specific plugin". The union of these edges must be acyclic.
- **`runtime`** ∈ `python_inproc` | `python_adapter` | `matlab_headless`.
  Python runtimes must use a `module.path:Symbol` `entry`; `python_adapter` must additionally
  declare `python_venv` (the kernel launches it in that interpreter). `matlab_headless` takes an
  `.m` entry and gets `MREX_CONTRACTS_DIR` injected instead.
- **`config_schema`** is a plugin-relative JSON Schema path, kept separate so plugin configuration
  can evolve without touching this contract.

Structural validation is all this schema does. SemVer arbitration, DAG cycle detection and priority
arbitration are L1 kernel behaviour and are deliberately not encoded here.
