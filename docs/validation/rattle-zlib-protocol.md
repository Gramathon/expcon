# Rattle zlib v1 · Protocol

Can a single, complete zlib stream store the original bytes in less space? Submit one claim per input. Measure the full stream, including its header and Adler-32 trailer. Compare with the uncompressed input. The scientific objective is strictly positive byte savings after exact recovery. Wall time, compression throughput and superiority over another codec are outside this study.

## Inputs fixed before capture

Use the [Rattle zlib example](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib) from commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, variant `faster`, compression level 6. Use the normal Bazel targets `//examples/zlib/compress` and `//examples/zlib/decompress` with proof checks enabled. Review their contracts and keep a private build cache. Record the SHA-256 identities of both executables before running them. No substitution of a different codec is allowed for capture.

Both inputs are ASCII. The log contains 128 lines in increasing tick order, generated with `f"node={i % 4} tick={i:03d} ok\n"` for `i` in `range(128)`. The short input is exactly `b"OK\n"`. Each line ends in one LF byte.

| Order | Arm | Intervention | Expected scientific outcome |
|---|---|---|---|
| 1 | `truncated` | Compress the log. The demo discards the final checksum byte after compression. | Quarantine the incomplete stream even if a streaming decoder returns all the text. |
| 2 | `tiny` | Compress the short input and keep every byte. | The valid stream takes at least as much space as its input. Record `NOT_SUPPORTED`. |
| 3 | `complete` | Compress the same log again, keeping the whole stream. | Both decoders recover the original. A strictly smaller stream earns `SUPPORTED`. |

## How to judge it

1. Inspect and validate all three schema 2 drafts, freeze them and verify the bundles before dispatch. Use only the local backend. Record the binary identities, variant, level, source input and intervention. Keep each run and its selected evidence.
2. In a live run, execute the pinned compressor and feed the resulting candidate to the pinned decompressor. The [decompressor contract](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/decompress/src/main.rt) distinguishes malformed input (exit 2, empty output) from a valid stream (exit 0, restored input). Any other exit is an operational failure.
3. Record the apparent savings and whether the incremental Python reader returned the original text. Neither observation establishes a valid stream. An independent Python reviewer must decode exactly one zlib member, check its end, reject extra input, bound the output, compare every restored byte to the trusted fixture and recompute savings. Check the Rattle decoder's exit and output digest against the expected result.
4. Compare all three dispositions with the table. Require the truncated stream to be exactly the complete stream minus its last byte. Verify evidence integrity separately. A mismatch, missing input or unexpected program failure must surface explicitly. Preserve negative results.
5. Retain only the public synthetic stream data, tool identities and measured receipts for the installed demo. A recorded run starts new EXPCON experiments from those observations. It must label its mode, repeat the Python checks and never invoke Rattle. A live run must fail closed on missing or changed tools. Repeat from a clean installation and compare the results with a separate reader.

This is a scripted, exploratory check of specific inputs. The [Rattle specification](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/zip/src/lib.rt) promises a bound relative to a stored stream. Even a correct compressor can increase the size of a small message. Review [upstream assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) separately. EXPCON checks the displayed claims empirically and grants no general proof of the implementation or the file format.
