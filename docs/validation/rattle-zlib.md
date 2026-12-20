# Does a correct compressor make this message smaller?

Try a three-byte message. `OK` and its newline take three bytes. The header and checksum of a zlib stream already need six. A compressor can restore every byte and still miss a storage target.

## Run it in seconds

From this checkout on Linux, use [uv](https://docs.astral.sh/uv/) and a fresh directory. If you have the [installed wheel](../INSTALLATION.md), run `expcon demo rattle-zlib --workspace NEW_DIRECTORY` directly.

```bash
scratch=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$scratch/controller"
uv sync --locked --python 3.12 --no-dev
controller="$UV_PROJECT_ENVIRONMENT/bin/expcon"
"$controller" demo rattle-zlib --workspace "$scratch/recorded"
python3 -I -S tools/validation/reproduce_zlib.py "$scratch/recorded"
```

[Recorded output](rattle-zlib-output.txt) from one Linux x86-64 host running CPython 3.12.14. The complete CLI command took **4.70 seconds** after installation. The example replaces the temporary directory in that transcript with `$scratch`.

**Recorded mode.** The wheel contains [the measured streams and decoder receipts](../../src/expcon/resources/examples/rattle_zlib/recording.json). Each invocation creates three new experiments, freezes all three before dispatch, runs the local Python stage, collects evidence and invokes the reviewer. It needs no Rattle installation, network connection or model after setup. It does not run a Rattle executable or check a proof. The [live version](#run-the-native-programs) runs both pinned programs.

## What happens to the last byte?

The scripted proposer asks the same question three times. Can we recover every input byte from one complete stream **and** save space? The [protocol](rattle-zlib-protocol.md) was [registered](https://github.com/Gramathon/expcon/commit/cb0670f886d82a13f2974e00bece507d6fa5ee15) before capture. The reviewer can report a negative saving. The contract requires `saved_bytes > 0` for scientific support.

| Candidate | Raw → stream, bytes | Rattle decoder | Independent review | Scientific verdict |
|---|---:|---|---|---|
| Log missing the last checksum byte | 2,432 → 296 | Exit 2, empty output | `TRUNCATED_STREAM` | `INCONCLUSIVE` |
| Complete `OK\n` | 3 → 11 | Exit 0, exact match | Grew by 8 bytes | `NOT_SUPPORTED` |
| Complete 128-line log | 2,432 → 297 | Exit 0, exact match | Saved 2,135 bytes | `SUPPORTED` |

In a live run, the [stage](../../src/expcon/resources/examples/rattle_zlib/producer.py) cuts a byte **after** compression in the first arm. The replay reads that damaged stream. A streaming reader returns all 2,432 bytes of text for both logs. The shorter stream looks better by one byte. Check [`eof`](https://docs.python.org/3/library/zlib.html#zlib.Decompress.eof) and the distinction appears. Only the intact log reaches the end of a valid stream.

The [reviewer](../../src/expcon/resources/examples/rattle_zlib/reviewer.py) runs in a separate interpreter, reads the original from a pinned fixture, bounds decoded size and rejects missing or extra bytes. It checks the decoder exit and output digest, then counts bytes itself. The producer's estimate and text match are proxies. Neither can earn support. Integrity verification succeeds even in the first case because the recorded evidence faithfully contains the damaged candidate. The reviewer quarantines that candidate. In the history, `prior` indexes this as `QUARANTINED`. The scientific verdict stays `INCONCLUSIVE`. All three decisions remain inspectable.

## What does Rattle establish?

An agent could implement a compression algorithm in [Rattle](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md) and write preconditions, postconditions and proofs in AnTT. Here we use the upstream [zlib example](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/README.md) unchanged. The [compression contract](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/zip/src/lib.rt) relates the encoded stream to a reference decoder. Its upper bound compares with a **stored zlib stream**, which includes format overhead. EXPCON compares with the **original bytes**. They are distinct claims. Even a verified encoder cannot keep a later process from cutting off its output.

```mermaid
flowchart TD
    A["Rattle source and AnTT contracts"] --> B["Proof-enabled build"]
    B --> C["Live run with pinned programs"]
    D["Recorded bytes and decoder receipt"] --> E["Fresh EXPCON run"]
    C --> F["Collect and verify the evidence"]
    E --> F
    F --> G{"One complete stream restores the input?"}
    G -->|No| H["Quarantine · inconclusive"]
    G -->|Yes| I{"Saved bytes greater than zero?"}
    I -->|No| J["Not supported"]
    I -->|Yes| K["Supported on this input"]
```

Python handles the fixture, handoff and independent reading. The [EXPCON script](../../src/expcon/zlib_demo.py) supplies contracts and uses the same control path as the route example. A research agent can still use any language for a proposal. This demo runs a scripted experiment on existing code and proofs. For an example of matching a proof artifact to a particular claim, see [the AnTT experiment](antt.md).

## Inspect and reproduce

Run in the shell you used above. Append `--json` to the demo command with a fresh workspace for the full contract and bundle identities, receipts, checks and run IDs.

```bash
(
  cd "$scratch/recorded"
  "$controller" inspect experiments/truncated --json
  "$controller" validate experiments/truncated
  "$controller" diff experiments/truncated
  "$controller" history --json
  "$controller" prior --json
)
```

The [standalone reader](../../tools/validation/reproduce_zlib.py) checks the selected evidence hashes, regenerates the inputs, reads raw DEFLATE and checks the header and exact checksum bytes separately. It compares its own decisions with the saved adjudications and the published capture. It imports no EXPCON code and runs no candidate program. Both Python checks rely on the host zlib library. The recorded Rattle decoder supplies a different implementation. The reader cannot authenticate an untrusted account, reconstruct the build or certify the standard. See the [measured results](rattle-zlib-results.json). Individual runs retain `NOT_EVALUATED` for reproducibility. The separate replay checks saved evidence, and a new native run repeats execution.

## Run the native programs

If you already built the matching tools, set `bin` to the absolute path of `rattle/bazel-bin/examples/zlib` inside your Rattle checkout. Use the same controller environment as above.

```bash
"$controller" demo rattle-zlib --workspace "$scratch/live" --rattle-bin "$bin"
python3 -I -S tools/validation/reproduce_zlib.py "$scratch/live"
```

The CLI checks both SHA-256 digests **before** making a workspace. A missing file, symlink at either executable or different digest stops the demo. There is no fallback. The frozen live bundle includes the program bytes, which the stage checks again and executes in a fresh temporary directory with local permissions. Live observations are compared with the recording after all three decisions. The local runs have a 30-second total stage limit each. Use a trusted host and build. EXPCON provides no sandbox.

<details>
<summary>Build from source on a separate Linux x86-64 machine or in a clean checkout</summary>

Read [upstream prerequisites](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) and [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) first. Allow hours for the bootstrap. Use an AVX2-capable x86-64 Linux host with sufficient memory, GNU tools, gcc, rustup and Bazelisk installed as `bazel`. The pinned checkout selects Bazel 9.3.1. Use a fresh clone and private build caches. Follow the [upstream agent instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/AGENTS.md) if you extend the example. The bootstrap recreates its own stage directories.

```bash
set -e
upstream=3237c1496bb7566637d2bacf51c67d8c984d4e56
git init -q "$scratch/rattle"
git -C "$scratch/rattle" fetch --depth 1 https://github.com/anthropics/rattle.git "$upstream"
git -C "$scratch/rattle" checkout --detach FETCH_HEAD
(
  cd "$scratch/rattle/rattle"
  test "$(git rev-parse HEAD)" = "$upstream"
  (cd ../antt && rustup target add x86_64-unknown-linux-musl)
  ./bootstrap.sh
  bazel --output_user_root="$scratch/bazel" build --lockfile_mode=error \
    --execution_log_json_file="$scratch/actions.json" \
    --define=variant=faster //examples/zlib/compress //examples/zlib/decompress
)
bin="$scratch/rattle/rattle/bazel-bin/examples/zlib"
sha256sum "$bin/compress/compress" "$bin/decompress/decompress"
```

Compare with the [recorded identities](../../src/expcon/resources/examples/rattle_zlib/recording.json) before running the native commands above. A matching digest binds the bytes to this capture. It says nothing about who built them. If your checkout is local, you can use `git clone --no-hardlinks --no-checkout /path/to/rattle "$scratch/rattle"` and check out the same revision instead of fetching from GitHub.

</details>

## What we ran

The bootstrap took 8 hours 16 minutes on one host. Stages 4 and 5 were byte-identical. With some dependencies already built, Bazel took another 18 minutes. We checked both `RattleVerdict` actions in the Bazel execution log. Neither came from cache. Each output digest matched the binary copied by `RattlePublish` and pinned in the study. These are local Bazel actions. No software was published.

We tested the stage interface with Python stand-ins during development. Only the upstream programs supplied the [recording](../../src/expcon/resources/examples/rattle_zlib/recording.json). A clean installation repeated the live run in 4.42 seconds with both tools already built. All three receipts matched. These are single wall-clock observations of the demo on one host. They cannot establish relative speed.

**Limits.** These are empirical results for two synthetic inputs at level 6 and one intentional truncation. The Rattle project describes the [compiler bootstrap](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bootstrap/README.md) and its trusted components. We relied on the upstream compiler and reference specification. We did not independently verify their correctness or correspondence to the RFCs. No speed, broad compression, agent-productivity or deployment claim follows. The release checks exercise recorded mode on the installed wheel. Native compilation stays optional.
