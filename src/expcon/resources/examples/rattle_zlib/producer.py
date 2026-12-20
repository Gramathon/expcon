"""Collect a zlib stream and decoder receipt, then try an optimistic read."""

import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path


def live(programs, spec, raw):
    # Execute the authenticated bytes from this bundle, never a tool from PATH.
    with tempfile.TemporaryDirectory() as folder:
        for name in ("compress", "decompress"):
            data = (programs / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != spec["rattle"]["sha256"][name]:
                raise ValueError("RATTLE_BINARY_MISMATCH")
            path = Path(folder) / name
            path.write_bytes(data)
            path.chmod(0o500)

        def run(name, data, *args):
            return subprocess.run(
                [str(Path(folder) / name), *args],
                input=data,
                stdout=subprocess.PIPE,
                cwd=folder,
                env={},
                timeout=10,
            )

        compressed = run("compress", raw, str(spec["rattle"]["level"]))
        compressed.check_returncode()
        stream = compressed.stdout
        if spec["arm"] == "truncated":
            stream = stream[:-1]  # Deliberate damage after Rattle returns.
        decoded = run("decompress", stream)
        if decoded.returncode not in (0, 2):
            decoded.check_returncode()
        return {
            "input_sha256": hashlib.sha256(raw).hexdigest(),
            "stream_b64": base64.b64encode(stream).decode("ascii"),
            "decoder_exit": decoded.returncode,
            "decoded_sha256": hashlib.sha256(decoded.stdout).hexdigest(),
        }


def main():
    bundle = Path(sys.argv[sys.argv.index("--bundle-root") + 1])
    output = Path(sys.argv[sys.argv.index("--output-root") + 1])
    contract = json.loads((bundle / "resolved_contract.json").read_bytes())
    spec = contract["scientific_parameters"]
    raw = spec["input"].encode("ascii")
    if spec["mode"] == "live":
        receipt = live(bundle / "source/codec", spec, raw)
    elif spec["mode"] == "recorded":
        receipt = spec["recording"]
    else:
        raise ValueError("UNKNOWN_MODE")
    stream = base64.b64decode(receipt["stream_b64"], validate=True)
    # A streaming reader can produce all the text before it sees the trailer.
    try:
        prefix = zlib.decompressobj().decompress(stream, len(raw) + 1)
    except zlib.error:
        prefix = None
    metrics = {
        "estimated_saving": len(raw) - len(stream),
        "prefix_matches": int(prefix == raw),
    }
    (output / "stream.json").write_text(json.dumps(receipt))
    (output / "metrics.json").write_text(json.dumps(metrics))


if __name__ == "__main__":
    main()
