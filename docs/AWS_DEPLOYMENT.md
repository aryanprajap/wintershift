# WinterShift — AWS Deployment & Integration Guide

> [!IMPORTANT]
> **Cost & Cloud Verification Policy:** No AWS cloud resources have been created automatically, and no personal funds are authorized without explicit AWS account verification and cost approval. All AWS artifacts below are designed for zero-cost local AWS verification first (using `boto3` + AWS SAM CLI / local AWS-compatible endpoint) and clean one-command promotion to AWS EC2 once credits/account eligibility are confirmed.

---

## 1. Dual-Mode AWS Architecture

### Mode A: Qualifying Local AWS Integration (Zero Spend, Verifiable Now)
1. **Boto3 AWS Integration Service (`backend/app/services/aws_service.py`):**
   - Uploads exported safety/optimization reports, ML model metadata, and DB snapshots to **S3**.
   - Publishes Protection Mode / critical hazard alerts to **SNS**.
   - Writes structured operational & risk telemetry to **CloudWatch Logs / Metrics**.
   - Supports `AWS_ENDPOINT_URL` for local AWS-compatible endpoint verification (e.g., LocalStack or Moto test server) so every `boto3` call executes against a real S3/SNS/CloudWatch API protocol locally with `0.00 USD` cloud spend.
2. **AWS SAM Serverless Watchdog (`infrastructure/sam/`):**
   - `infrastructure/sam/template.yaml` + `weather_watchdog/handler.py` defines an **AWS Lambda** function triggered on a 15-minute **Amazon EventBridge** schedule (`AWS::Serverless::Function`) that evaluates site weather risk conditions and triggers WinterShift reassessment / SNS alert dispatch.
   - Tested locally using Python invocation / `sam local invoke` without deploying paid cloud stacks.

### Mode B: Target AWS Cloud Deployment (Subject to Account & Cost Approval)
- **Compute:** Single `t3.small` (or `t3.micro` if Free Tier eligible) EC2 instance on **Ubuntu 24.04 LTS** running Docker & Docker Compose.
- **Networking & Reverse Proxy:** Nginx container handling HTTPS (Let's Encrypt / Certbot) on port 443 and HTTP redirect on port 80, proxying `/api/v1` to FastAPI (`8000`) and serving the React production static bundle.
- **Database Persistence:** PostgreSQL 16 running on a **private Docker network** (`127.0.0.1`/internal bridge only; port 5432 never exposed in Security Group) backed by an encrypted **EBS gp3** volume.
- **IAM & Secrets:** EC2 Instance Profile with least-privilege IAM policy (`infrastructure/aws/iam-policy.json`) scoped strictly to the WinterShift S3 bucket, SNS topic, and CloudWatch log group — zero long-lived access keys stored on the instance.

---

## 2. Security Group Rules (`infrastructure/aws/deploy-ec2.sh` / CloudFormation)

- Inbound `80/tcp` (HTTP -> HTTPS redirect) from `0.0.0.0/0`
- Inbound `443/tcp` (HTTPS) from `0.0.0.0/0`
- Inbound `22/tcp` (SSH) restricted strictly to `<ADMIN_IP>/32`
- **NO** inbound `5432/tcp` (PostgreSQL) or `8000/tcp` (Uvicorn) exposed publicly.

---

## 3. Deployment & Cleanup Sequence

1. Verify AWS identity & credits: `aws sts get-caller-identity` and AWS Billing console check.
2. Review [`AWS_COST_PLAN.md`](./AWS_COST_PLAN.md) and confirm explicit approval.
3. Provision IAM role + S3 bucket + SNS topic + CloudWatch log group via `infrastructure/aws/cloudformation-foundation.yaml`.
4. Launch Ubuntu 24.04 EC2 instance, attach instance profile, run `infrastructure/aws/bootstrap-ubuntu.sh`.
5. Configure `.env` from `.env.example`, start `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`.
6. Run `alembic upgrade head` and `python -m scripts.seed_demo`.
7. Verify `/health`, `/ready`, HTTPS certificate, and S3/CloudWatch evidence logs.
8. **Cleanup:** Run `docker compose down` and delete the CloudFormation stack + EC2 instance + EBS volume + Elastic IP immediately after hackathon judging to stop hourly charges.
