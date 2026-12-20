"""Independently check one complete stream against the trusted original."""

import base64
import hashlib
import json
import sys
import zlib


def reject(reason):
    return {"decision": "REJECT", "reason": reason}


def review(request):
    spec = request["parameters"]
    raw = request["fixtures"]["originals"]["cases"][spec["arm"]].encode("ascii")
    receipt = request["artifacts"]["stream.json"]
    if spec["mode"] == "recorded" and receipt != spec["recording"]:
        return reject("RECORDING_MISMATCH")
    if (
        spec["input"].encode("ascii") != raw
        or receipt["input_sha256"] != hashlib.sha256(raw).hexdigest()
    ):
        return reject("INPUT_MISMATCH")

    reader = zlib.decompressobj()
    try:
        stream = base64.b64decode(receipt["stream_b64"], validate=True)
        data = reader.decompress(stream, len(raw) + 1)
    except (TypeError, ValueError, zlib.error):
        return reject("INVALID_STREAM")
    if len(data) > len(raw) or reader.unconsumed_tail:
        return reject("EXCESS_OUTPUT")
    if reader.unused_data:
        return reject("TRAILING_BYTES")
    # Check the second decoder's receipt even when we expect rejection.
    code = receipt["decoder_exit"]
    expected = data if reader.eof else b""
    if (
        type(code) is not int
        or code != (0 if reader.eof else 2)
        or receipt["decoded_sha256"] != hashlib.sha256(expected).hexdigest()
    ):
        return reject("DECODER_DISAGREEMENT")
    if not reader.eof:
        return reject("TRUNCATED_STREAM")
    if data != raw:
        return reject("PAYLOAD_MISMATCH")
    if spec["arm"] == "truncated":
        return reject("INTERVENTION_MISSING")
    return {
        "decision": "ACCEPT",
        "observations": {"saved_bytes": len(raw) - len(stream)},
    }


if __name__ == "__main__":
    print(json.dumps({"protocol": "expcon-review-v1", **review(json.load(sys.stdin))}))
