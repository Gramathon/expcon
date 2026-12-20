# E14 · Binding an AnTT proof to the registered claim

**Experimental.** The checker accepted both a registered equality and a different true equality with the same theorem name. EXPCON admitted only the registered artifact. The example is optional and adds no runtime or build dependencies to the package.

## What was tested

A proof checker can accept a true statement about the wrong quantity. This pilot asks whether a [separately installed checker](../../tools/validation/antt/reviewer.py) can catch that substitution while retaining a positive control. The [protocol](antt-protocol.md) was recorded at `b6275ffe877a1e203c96649c1c541500c072d323` before the measured inputs were run. It is independent of E12's sample and acceptance rules.

We used the [AnTT proof assistant](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt) from the Rattle project. No Rattle compiler is in the EXPCON installation path. The [formal source](../../tools/validation/antt/claim.antt) declares an inductive type of unary costs, recursive addition and the numerals 1, 2, 8 and 15. The theorem `routes.balance` asks for a path between the sum of the four edge costs plus the saving and the direct cost. In this encoding the sum computes to fifteen, so the constant path at fifteen suffices.

The [public example](../../src/expcon/demo.py) supplies the assumed route 0 → 2 → 3 → 4 → 5. The study checks its listed costs and the direct cost in the Python graph before dispatch. That check and the human translation to a formal statement are outside the proof.

## What the controller decided

All four contracts were inspected, validated, frozen and bundled before the first measurement. The [scripted producer](../../tools/validation/antt/emit.py) always predicts `accepted_target = 1`. Each candidate artifact contains the exact submitted proof. The independent program receives a trusted fixture with the target statement and proof digests, project identity, permitted inputs and binary pins. It copies both checked programs and the submitted source into a fresh directory. Each case gets a private cache, an explicit executable path and no extra axiom, native or hole allowance.

The EXPCON contract uses a single external reviewer under schema 2. Its declared study is exploratory. Its declared evidence kind is empirical. It measures whether a particular registered artifact passed these tools. The underlying proof source and the printed type are separate artifacts for mathematical inspection. The review result cannot turn an unchecked external file into a formal EXPCON verdict.

The reviewer requires success of the front end and the named core recheck. It checks the two kernel labels, selected theorem name, ending status, enabled extensions, native answers and axiom report. It requires the exact printed type and compares the *whole proof file* and *the specification up to the proof body* to the target. Rejection withholds admission. Every result is followed by a separate direct invocation. The independent invocation preserves the printed type and detailed refusal messages in [the transcript](antt-report.json). It uses the same two binaries and assumptions.


## Results

All four producers completed. The contracts were compliant and their evidence passed integrity verification. Only P earned support for `accepted_target == 1`. The other three artifacts were quarantined and their scientific verdicts were `INCONCLUSIVE`.

| Case | Direct invocation | Independent review |
|---|---|---|
| P · 7 + 8 = 15 | Front end passed. Both kernels checked the registered theorem. | `AGREED`, `SUPPORTED` |
| N · 7 + 9 = 15 | Front end exited 1 with `BoundaryMismatch`. It found 15 where 16 was required. | `FRONT_END_REFUSED` |
| S · 7 + 9 = 16 | Front end and both kernels passed. Same theorem name, two altered endpoints. | `TARGET_MISMATCH` |
| H · 7 + 8 = 15 with unfinished body | Front end exited 1, with one hole. | `FRONT_END_REFUSED` |

N and H never reached the core checker. A direct reviewer invocation on P with the wrong `antt-core` digest returned `TOOL_PIN_MISMATCH`. With `antt` absent it returned `TOOL_MISSING`. Neither was treated as a disproof. There were no changes to the registered inputs, retries or exclusions. Syntax development used unrelated small constants and included rejected sketches of the interval term before measurement.

For P, the named core output reports `new` and `proved`, 20 items checked, eight dependencies of `routes.balance`, no enabled native extensions, no native answers and no axioms. Inspection of the printed definitions shows addition recursing on its first operand with zero and successor cases. Eight adds six successors to two. Fifteen adds seven successors to eight. The left endpoint adds 1, 2, 2, 2 and 8 in that order. The right endpoint is fifteen. In S, `next` is applied to both eight and fifteen. That is why checking the name and the exit code alone would admit a different proposition.

[First run](antt-report.json) on CPython 3.12.13 and [clean checkout repetition](antt-reproduction.json) on 3.12.14 used controller `0dec948832a755d51c7102d8ea81c4a354372ab3`. All frozen contract, bundle, reviewer input and artifact identities matched. Run IDs differed. Both direct kernel transcripts matched and the four decisions repeated. A separate invocation of the positive example below produced the same printed definitions and type. This is a same-host repeat using one tool build. Cargo reported 88 min 26 s for the original optimized build using two jobs on a shared host.

| Item | Measured SHA-256 |
|---|---|
| Registered specification | `56873e4217ce0273a1bdef4d77bc79de0f6e688fd7a5e8d37f4c154f6c5f68dc` |
| Complete source | `b693f927b231f6fa66b5da9cb6c03d1b59c839875d727bcbb25c3a41d3c03bbd` |
| `antt` | `b43a87a84ec8b0b4704825e646b508ff7af263497740785d4a720b0bed2740c2` |
| `antt-core` | `79af9d76f1ab3a07a22ecf7cfd0e8ce0836cd756deed3fcc7c315b2ac3f450ce` |

## Inspect the recorded examples offline

Run these commands from the candidate checkout, which contains the transcripts. The first two require only Python 3.10 or newer. The optional tests use the locked development dependencies in an isolated environment.

```bash
python3 -I -O -B tools/validation/antt/check_report.py
python3 -I -O -B tools/validation/antt/check_report.py docs/validation/antt-reproduction.json
UV_PROJECT_ENVIRONMENT="$(mktemp -d)/controller" uv run --locked --python 3.12 pytest -q tools/validation/antt/
```

The [auditor](../../tools/validation/antt/check_report.py) reconstructs each submitted artifact and matches digests, decisions, type and rejection diagnostics. The [adapter tests](../../tools/validation/antt/test_adapter.py) use stand-in executables. The [post-study controls](../../tools/validation/antt/test_transcript.py) compare the two receipts against the recorded binary identities and exercise altered copies. All 22 tests passed separately from the release suite. A transcript check cannot authenticate its origin, reconstruct all private run files or execute the kernels. Recheck the source to assess the proof.

## Reproduce the optional experiment

Start with a clean checkout of the revision recorded under `controller_source_commit` in the report. Use a trusted Linux x86-64 build host with Git, rustup, uv and Python 3.12. Review [the upstream toolchain](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/rust-toolchain.toml), sources, locks and build steps before executing them. Upstream source and dependency downloads are required for a cold build. The compiler and build dependencies can run code with the builder's permissions. The external build takes considerably longer than the five-minute EXPCON demo.

```bash
set -e
scratch=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$scratch/controller"
uv sync --locked --python 3.12 --no-dev
upstream=3237c1496bb7566637d2bacf51c67d8c984d4e56
git init -q "$scratch/rattle"
git -C "$scratch/rattle" fetch --depth 1 https://github.com/anthropics/rattle.git "$upstream"
git -C "$scratch/rattle" checkout --detach FETCH_HEAD
export CARGO_HOME="$scratch/cargo" RUSTUP_HOME="$scratch/rustup"
export CARGO_TARGET_DIR="$scratch/target" RUSTUP_TOOLCHAIN=nightly-2026-08-15
export CARGO_BUILD_JOBS=2 RAYON_NUM_THREADS=2
rustup toolchain install "$RUSTUP_TOOLCHAIN" --profile minimal --no-self-update
(
  cd "$scratch/rattle/antt"
  test "$(git rev-parse HEAD)" = "$upstream"
  echo 'c8c347f6a3fadb2ff47ae90d5407c86db8d345a13157a2f02df9d7765ea49447  Cargo.lock' | sha256sum -c -
  rustc -vV
  cargo --version --verbose
  cargo build --locked --release -p antt -p antt-core
)
sha256sum "$CARGO_TARGET_DIR"/release/{antt,antt-core}
"$UV_PROJECT_ENVIRONMENT/bin/python" -I -B tools/validation/antt/study.py \
  --workspace "$scratch/probe" --rattle "$scratch/rattle" \
  --bin-dir "$CARGO_TARGET_DIR/release"
python3 -I tools/validation/antt/check_report.py "$scratch/probe/report.json"
```

Use a fresh output directory each time. The [study](../../tools/validation/antt/study.py) requires the matching editable checkout, records the binaries actually supplied and provisions them by digest through a trusted fixture. It checks a clean upstream source revision and lock. It cannot authenticate how a given executable was built. The measured toolchain was `rustc 1.99.0-nightly` (`d453bdd8f092d099bc336f0bda4163f809ad18e0`), `cargo 1.99.0-nightly` (`eb98b54bc9f3c74519f43d066cb3fd02ebc88df0`), target `x86_64-unknown-linux-gnu`. Compare binary digests explicitly. Changed binaries constitute a new measurement. The script pins their bytes within that run. Paths in the private tool fixture affect contract and bundle identities. IDs and times are expected to vary across runs.

The front end receives a directory so that it leaves a fresh cache. The named recheck starts from that cache in a temporary project. The [upstream guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/core-checker.md) specifies why a successful folder check alone is insufficient. Read the printed definitions, target type and qualifications for each accepted theorem. To inspect a clean independent invocation for the positive case, use the same shell after building the tools.

```bash
mkdir -p "$scratch/direct/src" "$scratch/direct/cache"
cp tools/validation/antt/claim.antt "$scratch/direct/src/Lib.antt"
cp tools/validation/antt/project.json "$scratch/direct/antt-project.json"
(
  cd "$scratch/direct"
  ANTT_CACHE_DIR="$PWD/cache" "$CARGO_TARGET_DIR/release/antt" check src
  "$CARGO_TARGET_DIR/release/antt-core" --kernel both --show routes.balance cache
)
```

## What must be trusted

The translation from the public graph to the unary costs, choice of domain and meaning of the interval endpoints require review. The kernels share the build chain, loader, representation, printer and operating system. The front end relates source text to what was checked. Each invocation assumes a trusted local account and filesystem. A recheck with the two kernels adds coverage while leaving shared failure modes. See the upstream [acceptance conditions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/what-accepted-says.md) and the [EXPCON trust model](../../TRUST_MODEL.md).

The [route checkers](../../src/expcon/resources/examples/routes) address feasibility and optimality independently. E14 cannot establish the graph mapping, route validity, global optimality, correctness of generated machine code or correctness of EXPCON. No Rattle compiler verification was attempted. The registered artifact is intentionally exact. An alternative valid proof of the original proposition would need a new review. General proof admission remains deferred.
