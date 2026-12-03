#!/bin/bash
# Job-started hook of the home host's GitHub runner (ACTIONS_RUNNER_HOOK_JOB_STARTED,
# set by a root-owned systemd drop-in). A repository runner takes jobs from every
# workflow in the repository, so this refuses, before any step runs, every job but
# the home job of forward-on-home.yml on main, dispatched by hand by the Owner.
# GitHub does not let a workflow set GITHUB_* variables.
set -u
want() {
  if test "${!1:-}" != "$2"; then
    echo "cql-home runner refuses this job: $1 is '${!1:-}', not '$2'" >&2
    exit 1
  fi
}
want GITHUB_REPOSITORY hauwei1108/crypto-quant-lab
want GITHUB_REPOSITORY_ID 1425305902
want GITHUB_WORKFLOW_REF hauwei1108/crypto-quant-lab/.github/workflows/forward-on-home.yml@refs/heads/main
want GITHUB_REF refs/heads/main
want GITHUB_EVENT_NAME workflow_dispatch
want GITHUB_ACTOR_ID 56538181
want GITHUB_JOB home
exit 0
