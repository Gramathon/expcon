"""Exercise the installed CLI. The independent oracle reads persisted receipts separately."""

import argparse
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SPEC = HERE / "v1"
PROTOCOL = json.loads((SPEC / "protocol.json").read_bytes())
CLI = Path(sys.prefix) / "bin/expcon"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def save(path, data):
    with path.open("x") as out:
        json.dump(data, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


def installation(wheel):
    """Check module and resource bytes against the wheel before collecting evidence."""
    dist = importlib.metadata.distribution("expcon")
    require(sys.prefix != sys.base_prefix and CLI.is_file(), "Missing installed CLI")
    require(wheel.name == f"expcon-{dist.version}-py3-none-any.whl", "Wheel version")
    with zipfile.ZipFile(wheel) as package:
        members = [
            n for n in package.namelist() if n.startswith(("expcon/", "expcon_mcp/"))
        ]
        require("expcon/cli/__init__.py" in members, "Missing command implementation")
        for name in members:
            loaded = Path(dist.locate_file(name)).resolve()
            require(
                loaded.is_relative_to(Path(sys.prefix).resolve())
                and loaded.read_bytes() == package.read(name),
                "Installation mismatch " + name,
            )
    versions = {
        d.metadata["Name"].lower().replace("_", "-"): d.version
        for d in importlib.metadata.distributions()
    }
    require(
        not {"mcp", "pytest"} & versions.keys(), "Expected runtime dependencies only"
    )
    return {
        "python": sys.version.split()[0],
        "distributions": versions,
        "wheel_sha256": digest(wheel),
        "installed_files": len(members),
    }


class Trial:
    def __init__(self, root, log):
        self.root = root
        self.log = log

    def cli(self, *args, refs=(), allow_failure=False):
        for ref in refs:
            require(self.cli("validate", ref)["status"] == "VALID", ref)
        start = time.monotonic()
        child = subprocess.run(
            [CLI, *args, "--json"],
            cwd=self.root,
            capture_output=True,
            timeout=90,
            text=True,
        )
        elapsed = time.monotonic() - start
        try:
            result = json.loads(child.stdout)
        except ValueError:
            raise RuntimeError(
                f"Invalid CLI response for {args}: {child.stderr[-1000:]}"
            ) from None
        with self.log.open("a") as out:
            out.write(
                json.dumps(
                    {
                        "workspace": self.root.name,
                        "args": args,
                        "exit": child.returncode,
                        "seconds": elapsed,
                        "response": result,
                    },
                    allow_nan=False,
                )
                + "\n"
            )
        if child.returncode and not (allow_failure and child.returncode == 1):
            raise RuntimeError(f"CLI failed for {args}: {str(result)[:600]}")
        return result

    def prepare(self, profile, versions):
        self.root.mkdir()
        (self.root / "pyproject.toml").write_text(
            '[project]\nname="packing"\nversion="1"\n'
        )
        (self.root / ".venv").symlink_to(sys.prefix, target_is_directory=True)
        lock = self.root / "uv.lock"
        lock.write_text(
            'version=1\nrequires-python=">=3.10"\n[[package]]\n'
            'name="packing"\nversion="1"\nsource={virtual="."}\ndependencies=[]\n'
        )
        (self.root / "scripts").mkdir()
        shutil.copyfile(SPEC / "pack.py", self.root / "scripts/run_experiment.py")
        self.cli("init")
        arms = PROTOCOL["profiles"][profile]
        reviewers = [
            self.cli(
                "verifier",
                "install",
                str(SPEC / f"{name}.py"),
                "--id",
                name,
                "--version",
                "v1",
            )
            for name in ("arithmetic", "resources", "tare")
            if name != "tare" or "disagreement" in arms
        ]
        fixtures = [
            {
                "id": name,
                "partition": name,
                **self.cli("verifier", "fixture", str(SPEC / f"{name}.json")),
            }
            for name in ("development", "confirmation")
            if name != "confirmation" or "transfer" in arms
        ]
        order = json.loads((SPEC / "development.json").read_bytes())["domestic"]
        refs = {}
        for arm in arms:
            if arm == "repeat":
                refs[arm] = refs["optimise"]
                continue
            draft = self.cli(
                "init",
                "--name",
                arm,
                "--title",
                "Exact packing",
                "--hypothesis",
                PROTOCOL["hypothesis"],
                "--primary-metric",
                "minimum_saving",
                "--required-output",
                "metrics.json",
                "--required-output",
                "packing.json",
                "--max-runtime-seconds",
                "30",
            )
            ref = refs[arm] = draft["path"]
            initial = self.cli("inspect", ref)
            require(
                initial["state"] == "DRAFT" and not initial["frozen"],
                "Existing contract",
            )
            self.cli("validate", ref)
            path = self.root / draft["contract_path"]
            contract = yaml.safe_load(path.read_bytes())
            method = "optimise" if arm in ("transfer", "disagreement") else arm
            policy = {
                "protocol": "expcon-review-v1",
                "policy": "unanimous",
                "study": "prospective" if arm == "transfer" else "exploratory",
                "evidence_kind": "exact_witness",
                "artifacts": ["packing.json"],
                "verifiers": reviewers if arm == "disagreement" else reviewers[:2],
                "fixtures": fixtures if arm == "transfer" else fixtures[:1],
                "proxies": ["quoted_saving"],
                "gates": ["peak_weight"],
            }
            # Complete the CLI's new draft before the first preflight. Never edit a lock.
            contract.update(
                schema_version=2,
                bundle_identity_algorithm="expcon-bundle-v3",
                data={"kind": "synthetic", "environment": PROTOCOL["id"]},
                evaluation={
                    "primary_metric": "minimum_saving",
                    "acceptance": PROTOCOL["acceptance"],
                    "review": policy,
                },
                environment={
                    "dependency_lock": {"path": "uv.lock", "sha256": digest(lock)},
                    "distribution_versions": versions,
                },
                scientific_parameters={"method": method, "order": order},
            )
            path.write_text(json.dumps(contract, indent=2, sort_keys=True) + "\n")
            reviewed = self.cli("inspect", ref)
            require(
                not reviewed["frozen"]
                and reviewed["evaluation"] == contract["evaluation"],
                "Unexpected draft",
            )
            candidate = self.cli("preflight", ref, refs=[ref])["bundle_id"]
            frozen = self.cli("freeze", ref, "--expect", candidate, refs=[ref])
            require(
                frozen["contract_hash"] == reviewed["contract_hash"]
                and frozen["bundle_id"] == candidate,
                "Freeze mismatch",
            )
            require(
                not self.cli("diff", ref, refs=[ref])["divergence_detected"],
                "Divergence",
            )
            self.cli("bundle", ref, refs=[ref])
            self.cli(
                "verify-bundle", ref + "/bundle", "--expect", candidate, refs=[ref]
            )
        return refs

    def finish(self, run, ref, *, corrupted=False):
        checked = self.cli("verify", run, refs=[ref], allow_failure=corrupted)
        require(checked["verified"] is not corrupted, "Evidence admission mismatch")
        if not corrupted:
            self.cli("review", run, refs=[ref], allow_failure=True)
        # The invalid copy receives an administrative disposition only.
        verdict = self.cli("adjudicate", run, refs=[ref])
        selected = self.cli("result", run, refs=[ref])
        require(
            selected["adjudication_current"] is not corrupted
            and selected["historical_adjudication" if corrupted else "adjudication"]
            == verdict,
            "Restart lost a disposition",
        )
        result = {
            k: verdict[k]
            for k in (
                "run_id",
                "execution_status",
                "contract_status",
                "evidence_status",
                "independent_verification",
                "scientific_verdict",
            )
        }
        details = verdict["details"]
        for key in ("contract_hash", "bundle_id", "evidence_id"):
            result[key] = details[key]
        result["observations"] = details["review"].get("observations")
        return result

    def damage_copy(self, run, ref, evidence):
        shadow = Trial(self.root.parent / "corrupt", self.log)
        shadow.root.mkdir()
        for source in [
            "pyproject.toml",
            "uv.lock",
            "scripts",
            ref,
            f".expcon/runs/{run}",
        ]:
            dest = shadow.root / source
            original = self.root / source
            if original.is_dir():
                shutil.copytree(original, dest, symlinks=True)
            else:
                shutil.copyfile(original, dest)
        selected = evidence.relative_to(self.root) / "outputs/packing.json"
        with (shadow.root / selected).open("ab") as handle:
            handle.write(b" ")
        return shadow.finish(run, ref, corrupted=True)

    def register(self, refs):
        plan = {
            **PROTOCOL["campaign"],
            "opening_reference": digest(SPEC / "development.json"),
        }
        save(self.root / "plan.json", plan)
        prepare = self.cli("campaign", "prepare", "plan.json", refs=refs)
        self.cli(
            "campaign",
            "register",
            "plan.json",
            "--expect",
            prepare["plan_id"],
            refs=refs,
        )

    def checkpoint(self, refs):
        name = PROTOCOL["campaign"]["id"]
        state = self.cli("campaign", "checkpoint", name, refs=refs)
        key = state.pop("checkpoint_id")
        require(
            self.cli("campaign", "inspect", name, refs=refs) == state,
            "Lost campaign state",
        )
        return key

    def preserve(self, run, ref):
        directory = self.root / ".expcon/runs" / run

        def inventory():
            return {
                p.relative_to(directory): digest(p)
                for p in directory.rglob("*")
                if p.is_file()
            }

        before = inventory()
        first = self.cli("archive", run, refs=[ref])
        again = self.cli("archive", run, refs=[ref])
        self.cli("verify-archive", first["archive_id"], refs=[ref])
        require(
            before == inventory()
            and first["archive_id"] == again["archive_id"]
            and again["new_payload_bytes"] == 0,
            "Evidence preservation",
        )
        return {
            "archive_id": first["archive_id"],
            "new_bytes": first["new_payload_bytes"],
            "repeat_bytes": again["new_payload_bytes"],
            "unchanged_files": len(before),
        }

    def run(self, profile, versions):
        refs = self.prepare(profile, versions)
        campaign = PROTOCOL["campaign"]
        members = (
            {a["id"]: refs[a["id"]] for a in campaign["arms"]}
            if "transfer" in refs
            else {}
        )
        registered = sorted(set(members.values()))
        trials, checkpoints = {}, []
        if members:
            self.register(registered)
            checkpoints.append(self.checkpoint(registered))
        for arm, ref in refs.items():
            print(f"Executing {arm}", flush=True)
            self.cli("inspect", ref)
            if arm in members:
                call = ("campaign", "run", campaign["id"], arm)
                started = self.cli(*call, refs=registered)
                retry = self.cli(*call, refs=registered)
                require(
                    retry["status"] == "EXISTING"
                    and retry["run_id"] == started["run_id"],
                    "Duplicate dispatch after restart",
                )
            else:
                started = self.cli("run", ref, "--backend", "local", refs=[ref])
            run = started["run_id"]
            require(
                self.cli("status", run, refs=[ref])["state"] == "RESULTS_AVAILABLE",
                "Execution incomplete",
            )
            evidence = Path(self.cli("fetch", run, refs=[ref])["evidence_path"])
            if arm == PROTOCOL["corrupt_copy_of"]:
                trials["corrupt"] = self.damage_copy(run, ref, evidence)
            trials[arm] = self.finish(run, ref)
            trials[arm]["proxy"] = json.loads(
                (evidence / "outputs/metrics.json").read_bytes()
            )
            if arm in members:
                checkpoints.append(self.checkpoint(registered))
        archive = (
            self.preserve(trials["optimise"]["run_id"], refs["optimise"])
            if members
            else None
        )
        return {"arms": trials, "checkpoints": checkpoints, "archive": archive}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("profile", choices=PROTOCOL["profiles"])
    parser.add_argument("revision")
    args = parser.parse_args()
    installed = installation(args.wheel)
    destination = Path.cwd() / "evidence"
    trial = Trial(Path.cwd() / "workspace", destination / "cli.jsonl")
    measured = trial.run(args.profile, installed["distributions"])
    save(
        destination / "results.json",
        {
            "schema": 1,
            "profile": args.profile,
            "protocol": PROTOCOL["id"],
            "source_commit": args.revision,
            **installed,
            **measured,
        },
    )


if __name__ == "__main__":
    main()
