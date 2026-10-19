# Deployment spec: GitHub Actions → AWS OIDC → SSM → EC2

> **Status: SPEC ONLY — NOT DEPLOYED.** Nothing in this directory has been applied
> to AWS. No AWS resource, role, document, or bucket exists yet. Every AWS item below
> is **NOT VERIFIED** until a human runs it with their AWS credentials.

## 1. Target environment (as provided, not independently verified)

| Item | Value |
|---|---|
| Region | ap-east-2 (Taipei) |
| Instance | i-0505322df6b72ab44, t4g.medium (4 GiB), Amazon Linux 2023 arm64 |
| Docker / Compose | installed / v2.40.3 |
| Paper trading + FreqUI | `/opt/freqtrade` (webserver mode, `dry_run: true`), FreqUI via Cloudflare Tunnel + Access |
| Shared with | AI Quant Lab (**must not be modified or stopped**) |

## 2. Isolation design on the EC2

| | Research (this repo) | Paper trading (existing) | AI Quant Lab |
|---|---|---|---|
| Directory | `/opt/crypto-quant-lab/{repo,results,bin,etc}` | `/opt/freqtrade` | unchanged |
| Compose project | `cql-research` (one-shot `run --rm`) | existing project | unchanged |
| Ports | none | `127.0.0.1:8081` → Cloudflare Tunnel | unchanged |
| Data / results | `repo/user_data/{data,backtest_results,hyperopt_results}` | `/opt/freqtrade/user_data` | — |
| Strategy source | `repo/user_data/strategies` (research versions) | only the version frozen in `paper/` (copied manually) | — |
| Resources | 1 container at a time (`flock`), 1.5 GiB, 1 CPU, hyperopt `-j 1` | always-on bot | — |
| Who changes it | SSM document `CQL-Research` (fixed actions) | **human only** | **nobody from this project** |

Research containers never mount `/opt/freqtrade`, never publish ports, and never run
`docker stop/rm/prune` or `compose down`. `scripts/check_safety.py` (run in CI and
before every research job) rejects compose files that publish non-localhost ports,
mount absolute host paths or `docker.sock`, or use host networking.

## 3. Access path (least privilege)

```
workflow_dispatch (main only, environment "aws-research" with required reviewer)
  └─ OIDC token  sub = repo:hauwei1108/crypto-quant-lab:environment:aws-research
      └─ sts:AssumeRoleWithWebIdentity → role cql-github-research (1h)
          ├─ ssm:SendCommand   ONLY document CQL-Research + ONLY instance i-0505322df6b72ab44
          ├─ ssm:GetCommandInvocation / List*  (read-only)
          ├─ s3:GetObject      artifacts bucket runs/*, ssm-output/*
          └─ explicit Deny: AWS-* documents (AWS-RunShellScript …), Start/ResumeSession,
                            automation, Create/UpdateDocument, PutParameter, ec2:*, iam:*
CQL-Research document (Command, schema 2.2)
  └─ action ∈ {status, sync, download, pipeline}; gitSha ^[0-9a-f]{40}$;
     strategy ^[A-Z][A-Za-z0-9]{2,63}$; epochs ^[1-9][0-9]{0,3}$; hypothesis ASCII-safe
  └─ runs ONLY /opt/crypto-quant-lab/bin/cql-ssm-entry (root-owned, installed by hand)
        ├─ re-validates all arguments
        ├─ refuses any commit not on origin/main (only PR-reviewed code runs)
        ├─ runs as ec2-user, flock = one job at a time
        └─ uploads research/runs/<run_id> tarball to S3 → workflow opens a PR with the record
```

There is **no public endpoint and no free-form command path**: the role cannot use
`AWS-RunShellScript`, cannot open sessions, and cannot change the document. Code that
runs on the host is limited to what was merged into `main` through a reviewed PR.

Files:

- `cloudformation/cql-research-access.yaml` — role, SSM document, artifacts bucket, optional additive instance policy. cfn-lint: 0 errors / 0 warnings (ap-east-2).
- `ec2/cql-ssm-entry.sh` — entry point for the document.
- `workflow-templates/research-on-ec2.yml` — inactive workflow (outside `.github/workflows`).

## 4. Activation checklist (human, in order)

Each step needs AWS / GitHub admin access. Record completion in `research/MEMORY.md`.

1. **Check prerequisites (read-only):**
   - instance has an IAM instance profile with `AmazonSSMManagedInstanceCore` and appears in SSM Fleet Manager as *Online*;
   - `ec2-user` is in the `docker` group; `python3 --version` ≥ 3.9; `git` installed;
   - whether `token.actions.githubusercontent.com` OIDC provider already exists (IAM → Identity providers).
2. **EC2 layout** (as ec2-user unless noted):
   ```bash
   sudo mkdir -p /opt/crypto-quant-lab/{bin,etc,results} && sudo chown ec2-user: /opt/crypto-quant-lab /opt/crypto-quant-lab/results
   # read-only deploy key for the private repo (GitHub → repo → Settings → Deploy keys, no write access)
   ssh-keygen -t ed25519 -N '' -f ~/.ssh/cql_deploy && cat ~/.ssh/cql_deploy.pub
   GIT_SSH_COMMAND='ssh -i ~/.ssh/cql_deploy' git clone git@github.com:hauwei1108/crypto-quant-lab.git /opt/crypto-quant-lab/repo
   git -C /opt/crypto-quant-lab/repo config core.sshCommand 'ssh -i ~/.ssh/cql_deploy'
   sudo install -o root -g root -m 0755 /opt/crypto-quant-lab/repo/deploy/ec2/cql-ssm-entry.sh /opt/crypto-quant-lab/bin/cql-ssm-entry
   ```
3. **Manual smoke test on EC2 (before any automation):**
   ```bash
   cd /opt/crypto-quant-lab/repo
   python3 scripts/check_safety.py
   docker compose -f docker-compose.research.yml pull
   python3 scripts/research.py download
   python3 scripts/research.py pipeline EmaTrendV1 --no-hyperopt --hypothesis "baseline defaults"
   docker ps   # confirm /opt/freqtrade and AI Quant Lab containers are still running
   ```
4. **Deploy the stack** (CloudFormation console or CLI, region ap-east-2), parameters:
   `CreateOidcProvider=true` only if step 1 found none; `InstanceRoleName=<instance role>` (adds an
   *additive* S3 PutObject policy — review with whoever owns AI Quant Lab since the role is shared).
   Then `echo <ArtifactsBucketName> | sudo tee /opt/crypto-quant-lab/etc/artifacts-bucket`.
5. **GitHub:** create environment `aws-research` with required reviewer `hauwei1108`, deployment
   branches = `main`; environment variables `CQL_AWS_ROLE_ARN`, `CQL_ARTIFACTS_BUCKET`,
   `CQL_INSTANCE_ID=i-0505322df6b72ab44`. Settings → Actions → allow GitHub Actions to create PRs.
   Branch protection on `main`: require PR + CI (`safety`, `paper-guard`, `host-compat`, `test`).
6. Move the workflow template into `.github/workflows/` via PR; run `action=status` first.

Rollback: delete the CloudFormation stack (bucket is retained), remove
`/opt/crypto-quant-lab`. Neither affects `/opt/freqtrade` or AI Quant Lab.

## 5. Paper trading deployment (manual, out of automation scope)

The SSM document has no action that touches `/opt/freqtrade`. Promotion follows
`paper/README.md`: a human copies the locked strategy into
`/opt/freqtrade/user_data/strategies/`, switches that bot from `webserver` to `trade`
mode **with `dry_run: true`**, keeps `api_server` bound for the existing Tunnel, and
restarts only that compose project. Exchange keys stay empty (dry-run needs none).

## 6. Cost (rough, NOT VERIFIED against the pricing API)

EC2 already exists. Additional: S3 (KB-sized tarballs, 30-day expiry on SSM output),
SSM Run Command (no charge for standard commands), CloudFormation (free). Expected to be negligible.
