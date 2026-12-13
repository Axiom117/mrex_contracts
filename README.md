# mrex_contracts

L0 contract layer (SSOT) for the M-REx microkernel architecture. **No algorithms and no runtime
logic live here** — only language-neutral definitions plus validation.

`contracts/` is consumed two ways: mounted into the superproject as a Git submodule at
`contracts/`, and installed as a Python package (`mrex-contracts`, editable or from a wheel) so
every module can `from mrex_contracts import ...` instead of hardcoding `../../contracts`.

## Contracts

| Contract | Kind | Boundary | File |
| --- | --- | --- | --- |
| `PluginManifest` | JSON Schema + validator | plugin ↔ L1 microkernel | `schemas/manifest.schema.json`, `src/mrex_contracts/manifest.py` |
| `Pose6D`, `ToolState`, `ManipulatorState`, `TrajectoryPoint`, `TargetState` | JSON Schema + 64-byte binary frame bindings | real-time data plane (blackboard, ZMQ, HAL) | `schemas/<frame>.schema.json`, `src/mrex_contracts/frames.py`, `matlab/+mrex/+contracts/` |
| `TargetBatch` | JSON Schema + 4096-byte binary frame binding | vision → blackboard (one OS page) | same |
| `AssemblySpec` | JSON Schema | design domain → kinematics engine | `schemas/assembly_spec.schema.json` |
| `EvalReport` | JSON Schema | evaluation suite → DAG orchestrator | `schemas/eval_report.schema.json` |
| `IManipulatorDriver`, `IEndEffectorDriver`, `IKinematicModel` | SPI (behaviour) | callers ↔ any driver / solver | `spi/*.yaml` + `src/mrex_contracts/spi.py` |

`AssemblySpec` and `EvalReport` pin only the fields the spec names. Their provisional parts are
explicitly open: `AssemblySpec` module/port vocabulary belongs to the IV-chapter DSL, so those
shapes accept extra fields and will be tightened (MINOR) once the DSL is ratified.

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

### Validating

```python
from mrex_contracts import ManifestError, validate_manifest

try:
    manifest = validate_manifest(Path("adapters/microsupport_controller/manifest.yaml"))
except ManifestError as exc:
    for problem in exc.problems:          # every problem, not just the first
        print(problem.kind, problem.location, problem.message)
        # schema  provides[0].priority  '0 is less than the minimum of 1'
```

`validate_manifest()` accepts a parsed mapping, YAML/JSON text, or a `Path` (a `str` is always
content, never a filename) and returns the document as a dict so a loader can use the result
directly. Each `ManifestProblem` carries `location` (`provides[0].priority`, `<root>`),
`message`, and `kind` (`schema` / `semantic` / `parse`).

Validation needs `jsonschema` and `PyYAML`, declared as the optional **`validate`** extra so the
core stays importable with nothing installed. Without it the call raises
`ManifestValidatorUnavailable` telling you which extra to install, rather than a bare
`ModuleNotFoundError`.

```bash
uv sync --extra validate        # or: uv pip install 'mrex-contracts[validate]'
```

### Text contracts

```python
from mrex_contracts import validate_assembly_spec, validate_eval_report

spec = validate_assembly_spec(Path("out/assembly_spec.yaml"))
report = validate_eval_report(Path("out/eval_report.yaml"))
```

Both raise `DocumentError` (same shape as `ManifestError`: every problem, each with a `location`).

Two cross-contract details are encoded deliberately:

- `AssemblySpec.aruco_id` is bounded to `uint16` because the same value travels in
  `Pose6D.body_id` at runtime — an out-of-range id would truncate silently at the vision boundary.
- `EvalReport.metrics` is open (`additionalProperties: number`): the metric set grows with the
  research, and an unknown metric must not invalidate an otherwise usable report.

`is_valid: false` is a complete, schema-valid report — disqualification is a normal outcome.
See `examples/eval_report.invalid.example.yaml`.

### Scope

The schema pins structure and closed sets only. SemVer arbitration, DAG cycle detection and
priority arbitration need the whole plugin set, so they belong to the L1 kernel (T-B1/T-B3).
The validator adds only what one document can settle on its own: a plugin may not `requires`
itself.

## Real-time frames

Five fixed 64-byte DTOs and one 4096-byte batch replace text serialization on the data plane:
a producer writes ``to_bytes()`` into a shared-memory slot and any consumer — Python, MATLAB,
C# — reads the same bytes at the same offsets. Little-endian throughout, no implicit
padding, so ``struct.unpack_from`` and MATLAB's ``typecast`` see identical fields.

### Logical DTO schemas

Each frame's authoritative logical definition lives at ``schemas/<snake_case_name>.schema.json``.
These Draft 2020-12 schemas own field names, primitive types, units, constraints, defaults, and
known symbolic values. ``x-mrex-type`` distinguishes the physical numeric type (for example,
``uint16`` or ``float32``), ``x-mrex-unit`` records units, and ``x-mrex-values`` maps symbolic
names to numeric IDs or flag bits. The standard JSON Schema keywords remain sufficient to validate
diagnostic JSON/YAML representations; ``TargetBatch`` references ``TargetState`` rather than
duplicating its fields.

Change the logical DTO schema first, then align every language binding. The Python and MATLAB
classes are mappings, not competing definitions. ``tests/test_frame_schemas.py`` binds their
fields, defaults, primitive types, and known values to the schemas; golden-byte tests separately
pin binary compatibility. Byte order, offsets, alignment, and frame sizes remain binary-layout
concerns and are not encoded in these logical DTO schemas. Language bindings are currently
maintained by hand; generating them from the schemas is planned follow-up work.

| Frame | Offsets (bytes) |
| --- | --- |
| `Pose6D` | 0 `timestamp_ns` u64 · 8 `xyz` f64[3] · 32 `quat_xyzw` f32[4] · 48 `seq` u32 · 52 `reproj_error_px` f32 · 56 `body_id` u16 · 58 `flags` u16 · 60 `reserved` u8[4] |
| `ToolState` | 0 `timestamp_ns` u64 · 8 `tip_xyz` f64[3] · 32 `axis_vec` f64[3] · 56 `seq` u32 · 60 `tool_id` u8 · 61 `flags` u8 · 62 `confidence_q16` u16 |
| `ManipulatorState` | 0 `timestamp_ns` u64 · 8 `joint_positions` f64[6] · 56 `seq` u32 · 60 `device_id` u16 · 62 `state_flags` u16 |
| `TrajectoryPoint` | 0 `point_id` u32 · 4 `mode` u8 · 5 `override_flag` u8 · 6 `reserved0` u16 · 8 `feedforward_dt_ms` f32 · 12 `reserved1` u32 · 16 `target_values` f64[6] |
| `TargetState` | 0 `timestamp_ns` u64 · 8 `xyz` f64[3] · 32 `quat_xyzw` f32[4] · 48 `length_mm` f32 · 52 `width_mm` f32 · 56 `confidence` f32 · 60 `instance_id` u16 · 62 `class_id` u8 · 63 `flags` u8 |
| `TargetBatch` | 4096 B = 64 B header + 63 x 64 B slots. Header: 0 `frame_seq` u64 · 8 `timestamp_ns` u64 · 16 `valid_count` u16 · 18 `camera_id` u16 · 20 `reserved` u8[44] |

`TrajectoryPoint`'s reserved slots keep `target_values` on an 8-byte boundary, so the
payload can be typecast directly into a `double` array instead of unpacked field by
field.

```python
from mrex_contracts import Pose6D

pose = Pose6D(timestamp_ns=..., xyz=(x, y, z), quat_xyzw=(qx, qy, qz, qw))
slot[:] = pose.to_bytes()          # write
latest = Pose6D.from_bytes(slot)   # read
```

`TargetBatch.valid_count` is derived from `items`, never stored separately, so the header and the
payload cannot disagree; unused slots are zero-padded and readers must honour `valid_count` instead
of scanning all 63.

Integers are range-checked by ``struct``; a quaternion's norm and a pose's
reachability are domain questions and stay out of the wire format.

## SPI

Callers program against protocols, never concrete classes, so a real driver, a
headless MATLAB solver and an offline mock are interchangeable:

- `IPlugin` — `initialize(context)` / `start` / `stop` / `health_check`. Every plugin
  implements it; the kernel drives it. It is not routable, so it is absent from
  `provides[].interface`.
- `IManipulatorDriver` — `connect` / `disconnect` / `set_servo_enabled` /
  `stream_trajectory_point` / `get_state` / `emergency_stop`
- `IEndEffectorDriver` — `set_mode` / `get_status` / `reset`
- `IKinematicModel` — `get_model_info` / `forward_kinematics` / `inverse_kinematics` /
  `compute_jacobian`

`KernelContext` is what the kernel hands `initialize`: `plugin_id`, `config`,
`contracts_dir` (the injected `MREX_CONTRACTS_DIR`, or the Python package snapshot). Its L2 handle
members (blackboard, event bus, artifact store) are added once T-C1..C3 exist — safe,
because the kernel is the only implementer; `IPlugin` is the opposite case (every
plugin implements it) so its four methods are fixed up front.

Each interface also has a language-neutral spec in `spi/*.yaml`, because MATLAB and
C# cannot read a `typing.Protocol`. `tests/test_spi_spec.py` fails if the YAML and
the Protocol disagree on a method name, a parameter name, or optionality.

All protocols are `runtime_checkable` (member presence) **and** checked by mypy
(signature agreement). Note that protocol attributes are invariant: a context
implementation must annotate `config` as `Mapping[str, Any]`, not `dict`.

## MATLAB SDK

```matlab
addpath('matlab');
pose = mrex.contracts.Pose6D.unpack(bytes);   % 64 uint8 -> object
bytes = pose.pack();                          % object -> 64 uint8
s = pose.toStruct();                          % plain struct for legacy code

[root, v] = mrex.contracts_dir();             % MREX_CONTRACTS_DIR, else this checkout
schema = mrex.load_contract_schema('manifest.schema.json');
spi = mrex.contract_asset('spi', 'IPlugin.yaml');   % path only; MATLAB has no YAML reader
```

`load_contract_schema()` reads the same `schemas/` file the Python validator uses — it never copies
or regenerates one, so there is no second source of truth. `contracts_dir()` returns the `VERSION`
alongside the root so the caller (kernel bridge or plugin) can arbitrate it; MATLAB has no installed
package snapshot. SPI documents under `spi/` are located, not parsed: YAML handling stays with the
plugin that consumes it.

## Packaging

```bash
uv build      # -> dist/mrex_contracts-<ver>-py3-none-any.whl + .tar.gz
```

- **wheel** carries the Python bindings **and** a generated snapshot of `VERSION`, `schemas/` and
  `spi/` under `mrex_contracts/_assets`. Import it and use it; it needs no checkout.
- **sdist** carries the whole L0 layer — `VERSION`, `schemas/`, `spi/`, `matlab/`, `examples/`,
  `tests/` — because a source consumer also needs the language-neutral assets and the MATLAB SDK.

A Python module cannot tell MATLAB where the YAML lives, so asset addressing is dual-track
(6.2 §2.1): the kernel injects `MREX_CONTRACTS_DIR` for non-Python consumers, while Python reads
the snapshot inside its own package. Both tracks are pinned to the same `VERSION`.

```python
from mrex_contracts import asset, contracts_dir

contracts_dir()                                  # MREX_CONTRACTS_DIR (if version matches), else the package snapshot
asset("schemas", "manifest.schema.json")         # resolve any language-neutral file
```

Resolution order: `MREX_CONTRACTS_DIR` (must match the installed package's `VERSION`) → the bundled
`_assets` snapshot → `ContractAssetsNotFound` with an actionable message. A plain wheel install is
self-contained; a mismatch between an injected checkout and the installed package fails fast instead
of silently validating against another contract version.

MATLAB takes the same dual track, but ends at `mrex.contracts_dir()`: the injected
`MREX_CONTRACTS_DIR` wins, otherwise the checkout containing `matlab/` is used — there is no wheel
snapshot to fall back to. The returned `VERSION` is for the caller to arbitrate.

Installing for a subrepo — no relative paths anywhere in its code:

```bash
uv pip install -e ../mrex_contracts     # editable: the package and the checkout share one source tree
```

## Layout

```
mrex_contracts/
├── VERSION                                  # global L0 version (SemVer)
├── schemas/
│   ├── manifest.schema.json                 # plugin ↔ L1 microkernel
│   ├── pose6d.schema.json                   # authoritative logical binary DTO
│   ├── tool_state.schema.json               #   + tool/manipulator/trajectory/target
│   ├── target_batch.schema.json             #   → target_state.schema.json
│   ├── assembly_spec.schema.json            # offline text DTO
│   ├── eval_report.schema.json              # offline text DTO
│   └── spi.schema.json                      # shape of the spi/ documents
├── spi/
│   ├── IPlugin.yaml                         # language-neutral lifecycle method surface
│   ├── IManipulatorDriver.yaml
│   ├── IEndEffectorDriver.yaml
│   └── IKinematicModel.yaml
├── src/mrex_contracts/
│   ├── frames.py                            # frozen dataclass + struct bindings for all six frames
│   ├── spi.py                               # IPlugin / KernelContext / driver SPIs
│   ├── health.py                            # HealthState / HealthStatus
│   ├── manifest.py                          # validate_manifest() over the manifest schema
│   ├── documents.py                         # validate_assembly_spec() / validate_eval_report()
│   ├── paths.py                             # bundled asset lookup + version-checked override
│   └── _assets/                             # generated snapshot of VERSION, schemas/, spi/
├── scripts/sync_assets.py                   # refresh _assets after a contract change
├── matlab/+mrex/
│   ├── contracts_dir.m                      # MREX_CONTRACTS_DIR + checkout fallback
│   ├── contract_asset.m                     # resolve schemas/ and spi/ files
│   ├── load_contract_schema.m               # jsondecode an authoritative schema
│   └── +contracts/                          # struct mapping + pack/unpack per frame
├── examples/
│   ├── manifest.hal_microsupport.example.yaml           # python_adapter, priority 100
│   ├── manifest.hal_mock_simulator.example.yaml         # python_inproc, priority 10
│   └── manifest.synthesis_kinematic_engine.example.yaml # matlab_headless, synthesis
├── tests/
│   ├── test_manifest_schema.py              # manifest shape + invariants
│   ├── test_frames.py                       # 64-B/4096-B layouts, offsets, golden bytes
│   ├── test_frame_schemas.py                # DTO schemas ↔ Python/MATLAB bindings
│   ├── test_spi.py                          # structural conformance
│   ├── test_spi_spec.py                     # spi/*.yaml ↔ Python Protocol binding
│   ├── test_package.py                      # version / export / MATLAB-mirror checks
│   ├── test_matlab_parity.py                # runs the MATLAB suite when installed
│   ├── test_health.py                       # HealthStatus semantics
│   ├── test_validate_manifest.py            # validator: accepts, rejects, located errors
│   ├── test_documents.py                    # AssemblySpec / EvalReport contracts
│   ├── test_typing.py                       # runs mypy over the dummy implementations
│   ├── typing_dummies.py                    # typed IPlugin/driver implementations
│   ├── test_paths.py                        # bundled snapshot + injected-checkout resolution
│   ├── test_distribution.py                 # wheel/sdist + isolated virtualenv installation
│   └── fixtures/*.golden.{hex,json}         # bytes pinned across Python and MATLAB
├── MANIFEST.in                              # sdist carries the whole L0 layer
└── README.md
```

Text-contract schemas are **self-contained** (shared primitives inlined in `$defs`) so each
validates in isolation. ``TargetBatch`` is the deliberate exception among frame DTOs: it references
``TargetState`` by its schema ID instead of duplicating its definition. Documents may be JSON or
YAML; schemas validate the parsed object.

## Status

- `PluginManifest` v0.1.0 — draft; schema **and** `validate_manifest()` with structured errors.
- Binary frames (`Pose6D`, `ToolState`, `ManipulatorState`, `TrajectoryPoint`, `TargetState`,
  `TargetBatch`) — authoritative logical schemas, Python/MATLAB bindings aligned by tests, and
  byte-pinned shared golden fixtures.
- Text contracts `AssemblySpec` / `EvalReport` — schema + validator; provisional sub-shapes documented
  as open.
- SPI protocols — `IPlugin` / `KernelContext`, `IManipulatorDriver`, `IEndEffectorDriver`,
  and `IKinematicModel` are implemented in both the language-neutral `spi/*.yaml` specs
  and Python protocols, bound by tests.
- MATLAB SDK — frame pack/unpack plus `contracts_dir()` / `contract_asset()` /
  `load_contract_schema()`; schemas and SPI specs are read from the L0 root, never copied.
- Packaging: wheel + sdist verified by `tests/test_distribution.py` (sdist completeness, isolated
  wheel installation in an isolated virtual environment, import, and asset resolution from an
  unrelated cwd).
- Binary bindings use standard-library frozen dataclasses and `struct`; the JSON Schemas stay
  authoritative. Pydantic is not required by the zero-dependency L0 core.

## Tests

```bash
uv sync --all-extras
uv run pytest            # includes the MATLAB parity test when MATLAB is installed
uv run mypy              # static check of the contracts and dummy implementations
```

The MATLAB suite can also be run alone:

```bash
matlab -batch "addpath('matlab'); addpath('matlab/tests'); run_frame_tests(pwd)"
```

## Related repos

- Superproject: `mrex`
- Plugins: `mrex_type_synthesis`, `mrex_modularization`, `mrex_symbolic_kinematics`,
  `mrex_generative`, `mrex_path_planner`, `mrex_vision`, `mrex_microsupport_controller`
