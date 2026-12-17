# SemCache Lab | CS489 Phase 2

A runnable implementation of Project 4 (Semantic Caching for Reducing Cost and Latency in Cloud-Hosted LLM Applications). **No paid LLM API key or simulated answers.** SmolLM2-135M-Instruct generates real answers on CPU; MiniLM produces normalized 384-dimensional embeddings. The safety heuristic rejects matches with different explicit numbers or negation. It is inspired by safety-oriented caching in Phase 1, not a reproduction of vCache or a correctness guarantee.

## Deployment evidence (17 December 2026)

The supplied deployment archive and source files are byte-identical to the original Phase 2 package. The project was deployed in Stockholm (`eu-north-1`) with private `m7i-flex.large` workers. The supplied screenshots show a successful CloudFormation stack, a working `/health` response, raw and processed S3 objects, benchmark results, CloudWatch monitoring, and automatic scale-out from one to two healthy targets across `eu-north-1a` and `eu-north-1b`. See `docs/architecture.svg` and `docs/submission-checklist.md`.

The actual scaling demonstration used 480 sequential HTTP GET requests to `/health`, not the optional inference load-test script. To reproduce this particular test use `scripts/health_load_test.sh` after experiments finish. The preliminary aggregate figures in `results/preliminary-summary-transcribed.csv` are transcribed from the application's screenshot, not a replacement for the original JSON/CSV exports. The larger 1,080-request experiment was last seen running; no final results are claimed. Scale-in is not yet verified. Do not run a benchmark on a worker being scaled in: the job is in a process-local background thread; a saved job ID allows viewing saved status/results but does not restart interrupted computation.

## 0. Check your AWS account first
Use eu-north-1 (Stockholm) throughout. Check Billing → Free Tier / Credits, and verify services and instance types allowed by your account. New Free plan credits are finite; do not upgrade to Paid merely to deploy this project. This template creates a NAT gateway, ALB, public IPs, EC2, EBS, CloudWatch and DynamoDB; they consume credits or incur charges under paid plans. Delete the stack when finished. Prefer m7i-flex.large (8 GiB RAM) if the account and selected AZs support it; fallback t3.small has only 2 GiB and may be very slow or run out of memory despite 2 GiB swap. If unavailable, try c7i-flex.large (4 GiB) or another AZ/region with the same resources. No RDS, GPU, Bedrock or paid external API. Single NAT is a cost compromise and single point of egress failure. The full demo is intended to run for hours, not continuously.

## 1. Prepare files (Mac or Windows)
Extract the project zip. In the extracted folder you will see `deploy/app.zip` (ready to upload, do not unzip), `infra/stack.yaml`, source code and this guide. Source code is the repository content; upload to a private GitHub repository shared with the supervisor. Do not commit any AWS keys, `.pem` file, raw QQP dataset or private results. Dataset: https://huggingface.co/datasets/nyu-mll/glue/viewer/qqp/validation ; original source https://data.quora.com/First-Quora-Dataset-Release-Question-Pairs . Check dataset terms before sharing or redistribution; use privately for coursework.

Download the actual labelled validation split (not the unlabelled test split):
https://huggingface.co/datasets/nyu-mll/glue/resolve/20dc715f69ca43475b019f01531de29a3362c281/qqp/validation/0000.parquet
Rename it **qqp-validation.parquet**. Do not change the file format. If direct download fails, open the dataset Files tab and download the QQP validation parquet, recording its exact revision.

## 2. Create an S3 bucket (console)
1. S3 → Create bucket → General purpose → eu-north-1. Use a globally unique name e.g. `cs489-semcache-team-123456` (choose your own suffix).
2. Block all public access ON. Bucket versioning ENABLE. Default encryption SSE-S3. Create.
3. Create folders `raw`, `processed`, `results`, `deploy` (folder markers optional).
4. Upload `qqp-validation.parquet` under `raw/`. Upload the supplied `deploy/app.zip` under `deploy/`. Confirm exact key names. The EC2 code reads raw data directly from S3, processes in memory, writes processed pairs and results back to S3. No dataset local copy on EC2.
5. Screenshot bucket properties and object layout. Versioning preserves revisions for reproducibility but old versions consume storage.

## 3. Create the EC2 key pair and get your IP
EC2 → Key pairs → Create key pair → `semcache-key` → RSA / .pem. Keep private; do not share. No inbound SSH is allowed, so use Systems Manager Session Manager for diagnostics if needed. In the same browser search 'what is my IP' or open https://checkip.amazonaws.com/ . Copy your public IPv4 and append `/32`. Do not use 0.0.0.0/0. IP changes (e.g. university network) require updating AllowedCIDR in the stack. For live demonstration, set the current venue's public IP. HTTP is restricted to this CIDR but is not encrypted; only use non-sensitive public questions in the demo. Production would use HTTPS and user authentication.

## 4. Deploy infrastructure (CloudFormation)
1. CloudFormation → Stacks → Create stack → With new resources → Choose an existing template → Upload a template file → `infra/stack.yaml` → Next.
2. Stack name: `semcache-lab`. DataBucket: your bucket name (no s3://). AllowedCIDR: your IPv4/32. KeyName: semcache-key. InstanceType: m7i-flex.large if permitted. PrivateWorkers: true. Leave ImageId as supplied (Amazon Linux 2023 x86_64).
3. Next → leave defaults → acknowledge IAM creation → Submit. Watch Events for CREATE_COMPLETE. If a resource fails, read the exact failure; delete a rolled-back stack before retry. Never upgrade to Paid automatically. If NAT cannot be created under your Free plan, retry with PrivateWorkers=false only if permitted: EC2 uses public subnets and a public IP, but ingress still only from the ALB security group; this is a degraded networking design, not full B5. Document the actual topology. If the full stack is blocked, use a standalone EC2 instance and S3 to satisfy the mandatory gate (see fallback below).
4. Outputs → URL. Wait until EC2 → Target Groups → Targets shows Healthy, then open the URL. Initial user data installs Python, CPU PyTorch, dependencies and downloads two small Hugging Face models. Bootstrap logs are in `/var/log/semcache-bootstrap.log`; application logs are in CloudWatch and `sudo journalctl -u semcache -n 100 --no-pager`. Health check grace period is 20 min; if repeatedly replaced, troubleshoot before retrying to avoid spending credits. CloudFormation CREATE_COMPLETE does not prove that the app is healthy.
5. EC2 console: confirm instance has IAM instance profile, private subnet, no public IP (full mode), encrypted 20 GiB gp3 EBS. Screenshot AMI, type, key pair name, launch template user data, both subnet associations, routes, SG rules, ALB and target status. Do not show keys/passwords.
6. IAM: the rubric explicitly asks for one IAM user per actual member; if your AWS account recommends Team invitations instead, confirm the alternative with the instructor before claiming compliance. For traditional IAM users, create one per actual member, enable MFA, no access keys unless needed; use read-only scoped access for reviewers and a designated deployment administrator. Do not give everyone AdministratorAccess. The workload role is already created by stack with prefix-scoped S3, table-scoped DynamoDB, log-group-scoped CloudWatch permissions and SSM managed access. If using IAM users with console access, share temporary passwords privately and require reset. IAM account setup is manual; CloudFormation does not create team identities.

## 5. Live demo
Open the app. Run the same question twice in Verified mode, then a paraphrase. Show HIT/MISS, similarity, real measured latency, model-generated response, matched prompt and worker hostname. Try `What is Python 2?` then `What is Python 3?` to illustrate guard behavior if similarity crosses threshold; inspect the reason, do not promise a hit. Test No cache mode twice. Cache is shared by workers in DynamoDB (partition by policy, up to first 100 entries queried; 24-hour TTL, expired entries filtered). The experiments use isolated per-pair caches to control the comparison; they do not benchmark distributed DynamoDB retrieval cost. No private prompts.

## 6. Experiment and evidence
Use the UI: start 8 pairs, 1 run, seed 42 for smoke test. Then 20 pairs × 3 runs if credits/time allow. Seed varies by run (42, 43, 44). The experiment runs on EC2 in a background thread and writes `processed/<job>/pairs-*.json` and `results/<job>/report.json`, `status.json` to S3. Keep the worker running until complete, before load testing. Record job ID. Reopen it if the page refreshes; this views persisted status and does not resume an interrupted computation. Download JSON and CSV. The CLI starts a new experiment and exports a human review worksheet; do not run it while another benchmark is active:

```sh
python3 scripts/benchmark.py http://YOUR-ALB-DNS --pairs 20 --runs 3 --seed 42
```

The QQP validation file contains about 40k labelled pairs. Clean missing/empty data, remove reversed duplicate pairs, exclude exact equal pairs (exact repeat is added deliberately), limit prompts to 500 chars, and select a balanced labelled sample deterministically. No model training occurs: pretrained models, not a train/test classifier experiment. Each pair gets a cold seed query, an exact repeat and a paired query. The no-cache, exact, fixed thresholds 0.65/0.80/0.90 and verified 0.80 policies run the same trace in a randomized mode order per run. Timing includes embeddings, local cache search, actual generation on misses and insertion. It excludes dataset preprocessing and S3 result logging; separately measure interactive HTTP latency and AWS load-test throughput. QQP labels are a prompt-equivalence proxy: negative pairs accepted by cache count as proxy errors, not definitive wrong answers. The exact repeats are excluded from pair-error denominator; no pair hits means N/A, not 0% error. Review actual reused answers independently using `human-review.csv` and calculate the reviewed incorrect-answer rate; keep reviewer decisions and reasons. Small model answer quality is a limitation. The small balanced trace is controlled and not a real production request distribution.

Cost: report estimated inference token costs and savings separately from actual cloud charges. The illustrative price assumptions in code are $0.15/M input and $0.60/M output, not a claim about SmolLM or a current vendor tariff. Local model inference does not charge per token; actual AWS cost depends on instance time, NAT, ALB, EBS, etc. Compare per-policy latency, LLM calls, hit rates, proxy errors, p95 and estimated token cost. Do not claim net savings until embedding/cache infrastructure overhead is accounted for. Include actual Billing screenshot and report actual credit consumption; use zero out-of-pocket only if billing confirms.

## 7. Scaling test (only after benchmark completes)
Run from the allowed IP, with Python installed:
```sh
python3 scripts/load_test.py http://YOUR-ALB-DNS --minutes 8 --rps 1
```
This sends one real API request per second (mostly exact cache hits). Target tracking is set to 30 ALB requests/target/minute; ASG min 1, max 2, desired 1. Watch EC2 Auto Scaling Groups → Activity → new instance launched due to scaling policy; Target Groups → both healthy across two AZs. Model bootstrap can be slow; if necessary keep the test running for another short session within credit budget. Capture worker names and response times, ALB request count, scale activity and both healthy targets. Scaling is only demonstrated if AWS actually scales under load. If not, report honestly and diagnose metric, warmup, quota and health. Do not manually scale and claim automatic scaling. Save CLI output into evidence. CloudWatch dashboard `<stack>-monitoring`, Logs `/cs489/<stack>`, unhealthy-target alarm. Screenshot all three. Use actual metrics not guessed numbers.

## 8. Fallback if CloudFormation blocked
Priority is real EC2 workload, not a perfect diagram. Launch one allowed Amazon Linux 2023 x86_64 EC2 (m7i-flex.large preferred, 20 GiB encrypted gp3, public subnet with public IP, security group port 8000 only from your IP/32, no SSH; attach a role granting SSM and scoped S3 read/write as in the template). Use Session Manager, run the user-data installation commands from `infra/stack.yaml`, substitute bucket, region, and omit CACHE_TABLE and LOG_GROUP if not created. Use `BUCKET=your-bucket AWS_DEFAULT_REGION=eu-north-1` when running uvicorn. Open `http://PUBLIC-IP:8000`. Actual processing still runs on EC2. Document this topology and partial networking/scaling marks, not the full stack diagram.

## 9. Optional local smoke test (NOT AWS evidence)
Python 3.11 recommended. Mac:
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install torch==2.6.0
pip install -r requirements.txt
mkdir -p local_data/raw
# put qqp-validation.parquet in local_data/raw/
python -m uvicorn app:app --port 8000
```
Windows PowerShell: `py -3.11 -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, same pip commands, create local_data/raw manually, run `python -m uvicorn app:app --port 8000`. Open http://127.0.0.1:8000. Model downloads require internet. Unit tests: `python -m unittest discover -s tests -v`. Tests use doubles only for cache-logic testing; production has no simulated LLM fallback.

## 10. Cleanup
Download all results/evidence first. Delete CloudFormation stack after the live demo (this terminates ASG workers, removes ALB, NAT, EIP, endpoints, roles, cache table and log group; don't merely stop an ASG instance). Check stack DELETE_COMPLETE; EC2 instances terminated; NAT deleted; EIPs released; ALB gone; no stray EBS volumes. The separately created S3 bucket remains: if no longer needed, empty all versions/delete markers and delete bucket. Keep private local evidence and repository. For a future demo recreate stack from code, same bucket if retained, and rerun benchmark. Delete any manually created fallback resources. Review Billing again (usage can lag).

## Report / full mark checklist
Use provided IEEE template, abstract 150–250 words, keywords, Introduction, Related Work (3–6 Phase 1 papers; check bibliographic details), Dataset, Cloud Architecture, Methodology, Experimental Setup, Results, Limitations, Conclusion, Team Contributions and appendix. Include screenshot evidence named by rubric B1–B7, repository URL and reproducible commands. Phase 1 lists three members, rubric/template expects four; verify actual roster with instructor, do not invent a fourth student. All actual members attend live demo. CloudFormation bonus only after actual deployment; no Lambda/ECS bonus is claimed. Scores are instructor decisions.
