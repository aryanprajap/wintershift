# WinterShift — AWS Cost & Financial Control Plan

> [!WARNING]
> **Hard Financial Rule:** Never assume AWS Free Tier or promotional credits guarantee `$0.00` charges. Explicit user approval and AWS Billing verification are mandatory before creating any live AWS cloud resource. AWS Budget Alerts notify via email/SNS and are **not** automatic spending caps.

---

## 1. Estimated Monthly Cost Breakdown (`ap-south-1` / `us-east-1` reference estimates)

| Component | Configuration | Est. On-Demand Cost / Month | Notes & Hidden Charge Warnings |
|---|---|---|---|
| **Local Development Mode** | Boto3 + Local AWS Endpoint + SAM Local | **$0.00** | Zero AWS charges; used throughout development & verification. |
| **EC2 Compute** | `t3.micro` (2 vCPU, 1 GiB) vs `t3.small` (2 vCPU, 2 GiB) | ~$7.60 (`t3.micro`) – ~$15.20 (`t3.small`) | Free Tier (`750 hrs/mo` of `t3.micro`/`t2.micro`) applies only if account is within 12-month Free Tier eligibility; `t3.small` is NOT Free Tier. Watch T3 Unlimited CPU credit overages (`$0.05/vCPU-hr`)! |
| **EBS Storage** | 20–30 GiB `gp3` volume | ~$1.60 – $2.40 | Up to 30 GiB EBS Free Tier if eligible; unattached volumes & snapshots keep billing after instance stop! |
| **Public IPv4 Address** | 1 Public IPv4 attached to EC2 | **~$3.60 / month** (`$0.005/hr`) | AWS charges `$0.005/hour` for **all** public IPv4 addresses (note: Free Tier gives 750 hrs only for in-use public IPv4 attached to EC2 within Free Tier limits; idle Elastic IPs always bill!). |
| **S3 Storage & Requests** | < 1 GB reports, ML artifacts, DB backups | ~$0.03 – $0.25 | Apply lifecycle rule to expire old snapshots after 7 days. |
| **CloudWatch Logs** | Standard ingestion & 7-day retention | ~$0.50 – $1.50 | Ingestion costs `$0.50/GB`; set 7-day retention policy immediately so logs don't accumulate indefinitely. |
| **AWS SNS** | Email / HTTP alert notifications (< 1,000/mo) | $0.00 – $0.50 | SMS carries per-message international rates — **disable SMS** and use Email/HTTPS only! |
| **Data Transfer Out** | < 15 GB/month internet egress | ~$0.00 – $1.35 | First 100 GB/month out varies by Free Tier; avoid large binary downloads from S3. |
| **Total (Live Cloud, No Credits)** | Single-node EC2 + EBS + IPv4 + S3 + CW | **~$13.30 – $24.80 / month** (~$0.50–$0.85/day for 2-day hackathon demo) | **~$0.00** if covered by valid AWS Activate/hackathon credits or eligible Free Tier, EXCEPT watch public IPv4/snapshot/SNS SMS pitfalls. |

---

## 2. Services Explicitly Prohibited Without Approval

- Amazon EKS, Managed RDS, NAT Gateways (~$32+/mo + data processing!), Application Load Balancers (~$16+/mo), Amazon SageMaker Endpoints, Provisioned Amazon Bedrock Throughput, or OpenSearch clusters.

---

## 3. Mandatory Budget Guardrails (If Cloud Deployment Approved)

- Create an **AWS Zero-Spend Budget** (`$0.01` threshold if relying solely on Free Tier) or **`$5.00` Hackathon Cap Alert** with notifications at `50%`, `80%`, and `100%` of forecast and actual spend (`infrastructure/aws/budget-alert.json`).
- Run the cleanup script (`infrastructure/aws/cleanup-aws.sh` — terminates EC2, deletes unattached EBS volumes, releases Elastic IPs, empties S3 bucket) right after judging.
