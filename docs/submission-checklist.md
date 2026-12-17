# CS489 Phase 2 — submission checklist

Status based on supplied screenshots, original project archive and rubric, not live AWS access. No grades guaranteed.

| Criterion | Evidence available | Remaining evidence / action |
|---|---|---|
| A1 Problem and idea | Phase 1 literature review; working heuristic | Integrate verified references in report |
| A2 Prototype | Running AWS UI and health response | Capture live cache hit/miss examples |
| A3 Results | Preliminary 144-request screenshot | Original JSON and CSV; final 1,080-request benchmark; interpretation |
| A4 Reproducibility | Source, README, scripts, template, tests | Upload repository and grant supervisor access |
| B1 Architecture | Deployment-specific diagram in docs | Include in report; verify actual console configuration |
| B2 EC2 | Running workers, service status, cloud inference | Console screenshots: AMI, launch template/user data, key pair name, encrypted 20 GiB EBS configuration, instance type; justification |
| B3 Storage | Raw/processed/results and Block Public Access screenshots; version ID and SSE-S3 for app object | Bucket Properties screenshot (versioning and default encryption); EBS evidence |
| B4 IAM | Workload policy and instance role; SSM connection; one team invitation | Rubric explicitly requires one IAM user per member; confirm alternative with instructor or create approved identities securely; verify all members |
| B5 Networking | Private workers and template configuration | VPC resource map, route tables, security group screenshots |
| B6 Scaling | Alarm triggered, scale-out event and 2 healthy targets across 2 AZs | Optional scale-in screenshot; rubric requires scaling under load, already observed |
| B7 Monitoring | Dashboard, logs and alarms screenshots | Include in report |
| C3 CloudFormation bonus | Template and CREATE_COMPLETE | Commit template to repository |
| D1 Submission | Supplied report template | Complete report, actual cost screenshot, confirmed roster/contributions, repository link |
| D2 Presentation | Working cloud demo | Slides, timed live demo with all members; confirm roster with instructor |

## Files to provide for finalization
- Original preliminary and final benchmark JSON evidence and summary CSV (download from the UI or obtain report.json from S3). Do not start another benchmark just to export existing results.
- Updated billing/credits or usage screenshot; initial $100 balance is not evidence of final charges.
- Confirm actual member names, IDs, university emails and contributions privately. Phase 1 lists three names, rubric expects four. Do not invent a fourth.
- Remaining console screenshots noted above; scale-in optional evidence. Team identities and instructor acceptance if relevant.
- Provide the private repository link after uploading, and grant authorized supervisor access.

The report and presentation are not included as final deliverables. This package is a source repository, with an architecture diagram and a documented preliminary summary.
