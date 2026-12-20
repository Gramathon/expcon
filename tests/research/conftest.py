"""Disposable controller workspaces. No external services or private research inputs."""

import pytest

from expcon.campaign import Campaign
from expcon.demo import GRAPH, execute, finish, freeze, prepare, route_contract
from expcon.hashing.digest import sha256_hex


@pytest.fixture
def study(tmp_path):
    class Study:
        def __init__(self):
            self.root = tmp_path / "workspace"
            self.policy = prepare(self.root, GRAPH)
            self.campaign = Campaign(self.root)
            self.service = self.campaign.service

        def contract(self, name="best", route=None):
            return route_contract(
                self.root, GRAPH, route or [0, 2, 3, 4, 5], self.policy, name
            )

        def draft(self, name="best", route=None):
            return freeze(self.service, self.contract(name, route))

        def completed(self, name="best", route=None):
            ref = self.draft(name, route)
            run_id = execute(self.service, ref)
            return finish(self.service, ref, run_id)

        def plan(self):
            return {
                "id": "routes",
                "schema_version": 1,
                "max_runs": 2,
                "opening_reference": sha256_hex(GRAPH),
                "objective": ["followup"],
                "arms": [
                    {
                        "id": "followup",
                        "experiment": self.draft(),
                        "family": "paths",
                        "requires": {"base": "NOT_SUPPORTED"},
                        "control": "base",
                    },
                    {
                        "id": "base",
                        "experiment": self.draft("control", [0, 5]),
                        "family": "paths",
                    },
                ],
            }

        def register(self, plan):
            reviewed = self.campaign.prepare(plan)
            return self.campaign.register(plan, reviewed["plan_id"])

        def run(self, name):
            run_id = self.campaign.run("routes", name)["run_id"]
            ref = self.campaign.inspect("routes")["arms"][name]["experiment"]
            return finish(self.service, ref, run_id)

    return Study()
