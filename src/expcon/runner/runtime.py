"""Wall-clock admission and stop requests for local stages.

Only the submitting worker owns a process handle. Clients persist intent without
sending a signal or deciding whether execution actually stopped.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from expcon.lifecycle.experiment_state import ExperimentLifecycle
from expcon.lifecycle.state import RunState
from expcon.util.json_io import atomic_json, file_lock
from expcon.util.path import safe_identifier

DEFAULT_STAGE_SECONDS = 300
MAX_SECONDS = 2_147_483_647
POLL_SECONDS = 0.2
ACTIVE = {
    RunState.CREATED,
    RunState.CONTRACT_VERIFIED,
    RunState.BACKEND_SELECTED,
    RunState.DATA_VERIFIED,
    RunState.STAGE_STARTED,
    RunState.SUBMITTED,
    RunState.PENDING,
    RunState.RUNNING,
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def runtime_limit(execution: dict) -> int | None:
    """Validate explicitly, since a JSON Schema integer may also accept 1.0."""
    if "max_runtime_seconds" not in execution:
        return None
    limit = execution["max_runtime_seconds"]
    if type(limit) is not int or not 1 <= limit <= MAX_SECONDS:
        raise ValueError("INVALID_MAX_RUNTIME_SECONDS")
    if "local" not in execution.get("allowed_backends", []):
        raise ValueError("RUNTIME_LIMIT_REQUIRES_LOCAL")
    return limit


def _pending_local(root: Path, run_id: str) -> bool:
    for file in (root / ".expcon/requests").glob("*.json"):
        if file.name.endswith(".pid.json"):
            continue
        payload = json.loads(file.read_bytes())
        if payload.get("run_id") == run_id:
            if payload["request"]["backend"] != "local":
                raise ValueError("STOP_REQUIRES_LOCAL")
            return payload["status"] in {"QUEUED", "DISPATCHING"}
    return False


def request_stop(root: Path, run_id: str) -> dict[str, Any]:
    """Request a stop, serialized against final outcome selection."""
    safe_identifier(run_id)
    lifecycle = ExperimentLifecycle(root)
    directory = lifecycle.run_dir(run_id)
    try:
        run = lifecycle.load_run(run_id)
    except KeyError:
        if not _pending_local(root, run_id):
            raise ValueError("RUN_NOT_FOUND") from None
    else:
        if run.backend != "local":
            raise ValueError("STOP_REQUIRES_LOCAL")
        if run.state not in ACTIVE and not (directory / "stop-request.json").is_file():
            raise ValueError("RUN_NOT_ACTIVE")
    with file_lock(directory / ".runtime.lock"):
        previous = directory / "stop-request.json"
        status = runtime_status(directory)
        if previous.is_file():
            request = json.loads(previous.read_bytes())
            # A deadline may already have fired while the worker was draining
            # the stopped process. The worker's recorded outcome takes precedence.
            outcome = status.get("outcome")
            return {
                **request,
                "status": outcome
                if outcome in {"CANCELLED", "TIMED_OUT"}
                else "STOP_REQUESTED",
            }
        if (
            (directory / "status.txt").exists()
            or (directory / "results.json").exists()
            or status.get("outcome") not in {None, "RUNNING"}
        ):
            raise ValueError("RUN_NOT_ACTIVE")
        request = {"run_id": run_id, "requested_at": now()}
        atomic_json(previous, request, replace=False)
        return {**request, "status": "STOP_REQUESTED"}


def runtime_status(directory: Path) -> dict[str, Any]:
    """The monotonic clock is shared across clients on the same booted local host."""
    path = directory / "runtime.json"
    if not path.is_file():
        if (directory / "stop-request.json").is_file():
            return {"outcome": "QUEUED", "stop_requested": True}
        return {}
    record = json.loads(path.read_bytes())
    if record["outcome"] == "RUNNING":
        elapsed = time.monotonic() - record["started_monotonic"]
        record["elapsed_seconds"] = elapsed if elapsed >= 0 else None
        limit = record["max_runtime_seconds"]
        record["remaining_seconds"] = (
            max(0.0, limit - elapsed) if limit and elapsed >= 0 else None
        )
        record["stop_requested"] = (directory / "stop-request.json").is_file()
    return record


def stop_process_group(process: subprocess.Popen[str]) -> tuple[str, str]:
    """Terminate the session we launched. Never consult a PID supplied by a client."""
    if process.returncode is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        return process.communicate(timeout=2.0)
    except subprocess.TimeoutExpired as exc:
        # A deliberately detached descendant may hold an inherited pipe. Do not
        # block the controller indefinitely, or claim to contain such programs.
        for stream in (process.stdout, process.stderr):
            if stream:
                stream.close()
        process.wait(timeout=2.0)

        def text(value):
            return (
                value.decode(errors="replace")
                if isinstance(value, bytes)
                else value or ""
            )

        return text(exc.stdout), text(exc.stderr)


class LocalRuntime:
    """One absolute deadline across the ordered stage sequence."""

    def __init__(self, directory: Path, execution: dict):
        self.directory = directory
        self.limit = runtime_limit(execution)
        self.started = time.monotonic()
        self.deadline = self.started + self.limit if self.limit is not None else None
        self.record: dict[str, Any] = {
            "outcome": "RUNNING",
            "max_runtime_seconds": self.limit,
            "default_stage_seconds": DEFAULT_STAGE_SECONDS
            if self.limit is None
            else None,
            "started_at": now(),
            "started_monotonic": self.started,
            "stage_id": None,
        }
        self.reason: str | None = None
        atomic_json(directory / "runtime.json", self.record, replace=False)

    def begin(self, stage_id: str) -> bool:
        self.record["stage_id"] = stage_id
        atomic_json(self.directory / "runtime.json", self.record)
        return self.check()

    def check(self, deadline: float | None = None) -> bool:
        if self.reason is None:
            if (self.directory / "stop-request.json").is_file():
                self.reason = "CANCELLED"
            else:
                end = self.deadline if deadline is None else deadline
                if end is not None and time.monotonic() >= end:
                    self.reason = "TIMED_OUT"
        return self.reason is None

    def wait(self, process: subprocess.Popen[str], started: float) -> tuple[str, str]:
        end = (
            self.deadline
            if self.deadline is not None
            else started + DEFAULT_STAGE_SECONDS
        )
        try:
            while self.check(end):
                try:
                    output = process.communicate(
                        timeout=max(0.001, min(POLL_SECONDS, end - time.monotonic()))
                    )
                except subprocess.TimeoutExpired:
                    continue
                self.check(end)
                return output
            return stop_process_group(process)
        except BaseException:
            if process.returncode is None:
                stop_process_group(process)
            raise

    def finish(self, success: bool) -> dict[str, Any]:
        with file_lock(self.directory / ".runtime.lock"):
            self.check()
            elapsed = time.monotonic() - self.started
            if self.reason is None and self.limit is not None and elapsed >= self.limit:
                self.reason = "TIMED_OUT"
            self.record.update(
                outcome=self.reason or ("COMPLETED" if success else "FAILED"),
                elapsed_seconds=elapsed,
                remaining_seconds=max(0.0, self.limit - elapsed)
                if self.limit
                else None,
                stop_requested=(self.directory / "stop-request.json").is_file(),
                ended_at=now(),
            )
            atomic_json(self.directory / "runtime.json", self.record)
            return self.record
