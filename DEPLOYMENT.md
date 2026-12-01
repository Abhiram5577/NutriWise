# NutriWise HIPAA-Aware Cloud Deployment Guide

This guide outlines how to deploy NutriWise in a HIPAA-eligible cloud architecture (such as **AWS ECS Fargate + Amazon RDS for PostgreSQL** or **GCP Cloud Run + Cloud SQL for PostgreSQL**).

---

## 1. Architecture Overview

- **Frontend (`frontend/Dockerfile`):** Multi-stage Node 20 build served by Nginx with strict security headers (`Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy`).
- **Backend (`backend/Dockerfile`):** Slim Python 3.11 container running as a non-root user (`appuser`) with Uvicorn workers, `Strict-Transport-Security` + browser security headers, and a PHI-safe HTTP audit logger (`nutriwise.audit`) that records only `user_id`, HTTP method, endpoint path, status code, and UTC timestamp (never health payloads).
- **Database:** Managed PostgreSQL 16 with enforced TLS connections (`sslmode=require`) and automated encrypted backups.

---

## 2. Encryption in Transit & At Rest

### Encryption in Transit (TLS 1.2+)
- Terminate HTTPS at your cloud Application Load Balancer (AWS ALB with ACM certificate) or Cloud Run managed TLS endpoint.
- Enforce HTTP-to-HTTPS redirects at the load balancer; HSTS (`max-age=63072000; includeSubDomains; preload`) is emitted by both Nginx and FastAPI.
- Require TLS between FastAPI and PostgreSQL by setting `sslmode=require` (or `sslmode=verify-full` with your cloud provider's root CA bundle) in `DATABASE_URL`.

### Encryption at Rest (AES-256)
- **PostgreSQL:** Enable KMS-managed **AES-256** storage encryption on Amazon RDS (`StorageEncrypted: true`) or Google Cloud SQL (CMEK/Google-managed AES-256).
- **Backups & Snapshots:** Enable encrypted automated snapshots with at least **30-day** (or compliance-required) retention and cross-region replication if needed.
- **Secrets:** Store `SECRET_KEY`, `DATABASE_URL`, and `USDA_API_KEY` in **AWS Secrets Manager** or **GCP Secret Manager** with 90-day automatic rotation for JWT signing keys.

---

## 3. HIPAA-Eligible Cloud BAA & Hardening Checklist

- [ ] **Execute BAA:** Sign a Business Associate Agreement (BAA) with your cloud provider (AWS Artifact BAA or GCP HIPAA BAA) covering only HIPAA-eligible services (e.g., ECS/Fargate, RDS PostgreSQL, Secrets Manager, CloudWatch / Cloud Run, Cloud SQL, Secret Manager, Cloud Logging).
- [ ] **Private Networking:** Place PostgreSQL in private VPC subnets with no public IP; allow inbound port `5432` only from the backend security group / serverless VPC connector.
- [ ] **Least-Privilege IAM:** Grant backend task/service roles read-only access to the specific production secret ARN/path.
- [ ] **PHI-Safe Audit Logging:** Ship `nutriwise.audit` logs to immutable log storage (CloudWatch Logs / Cloud Logging with retention lock). Verify no request/response bodies containing dietary logs, symptoms, or lab results are written to stdout.
- [ ] **Container Security:** Run `backend/Dockerfile` as non-root `appuser`, scan images in CI before pushing to ECR/Artifact Registry, and disable root SSH access.
- [ ] **Local Smoke Test:** Copy `.env.production.example` to `.env.production` and run:
  ```bash
  docker compose -f docker-compose.prod.yml up --build
  ```
