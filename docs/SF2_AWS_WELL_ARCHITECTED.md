# AWS Well-Architected — Zappora SF2 Production

Account **386441242657**, region **us-east-1**. This maps platform decisions to the [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html).

## Operational Excellence

| Decision | Implementation |
|----------|----------------|
| Infrastructure as code | CDK + ASL in `infra/`, deploy scripts in `scripts/` |
| Strict deploy gates | `SF2_QUALITY_GATE_STRICT=true` on platform Lambdas |
| Failed pipeline visibility | SF2 ASL uses `Fail` state (not silent `Pass`) |
| Compliance audit trail | `SF2_COMPLIANCE_AUDIT=true` → CloudWatch `/zappora/compliance/audit` |
| Observability | Per-plan log group naming in `zone_provisioner.py`; retention enforced by setup script |

## Security

| Decision | Implementation |
|----------|----------------|
| Production auth | `ZAPPORA_PRODUCTION_AUTH=true` — Cognito only, no local fallback |
| RBAC | `auth_rbac.py` server-side on protected tenant routes |
| Cognito provisioning | IAM policy via `setup-cognito-provision-iam.ps1` |
| Payment verification | HMAC verify in production; mock bypass disabled |
| Regulated verticals | Finance/gov/gaming removed; healthcare Scale-only with consent API |
| Secrets | Lambda env from AWS console/scripts — never committed to git |

## Reliability

| Decision | Implementation |
|----------|----------------|
| Step Functions orchestration | `sf2-production-deployment` with explicit failure handling |
| Preview-first HTML | Reduces truncated Bedrock output in live deploys |
| Artifact IAM | S3 `previews/*`, `artifacts/*`, `live/*` on deploy Lambda role |
| Lambda timeout | `sf2-hybrid-pipeline` 900s for long builds |

## Performance Efficiency

| Decision | Implementation |
|----------|----------------|
| CloudFront CDN | Live apps at `d1m9w6nt5ms7rk.cloudfront.net` |
| Per-plan tenant APIs | Launch / Growth / Scale API Gateway isolation |
| Response trimming | Preserves presigned S3 URLs in deploy responses |

## Cost Optimization

| Decision | Implementation |
|----------|----------------|
| Shared platform Lambdas | Single deploy API + SF2 pipeline vs per-tenant Lambdas at Launch |
| Log retention by plan | Launch 14d, Growth 30d, Scale 90d (CloudWatch) |
| Test Razorpay keys | `RAZORPAY_MODE=test` until live keys provided |

## Sustainability

| Decision | Implementation |
|----------|----------------|
| Right-sized builds | Quality gate blocks incomplete mobile/web artifacts |
| Avoid duplicate deploys | Strict gates reduce failed re-runs |

## Production env vars (set by `scripts/setup-production-env.ps1`)

| Variable | Value / purpose |
|----------|-----------------|
| `SF2_QUALITY_GATE_STRICT` | `true` — block deploy on smoke failures |
| `ZAPPORA_PRODUCTION_AUTH` | `true` — Cognito-only auth |
| `SF2_COMPLIANCE_AUDIT` | `true` — audit log for Zone B/C tenants |
| `SNS_PUSH_TOPIC_ARN` | SNS topic for Scale push (created if missing) |
| `ROUTE53_HOSTED_ZONE_ID` | `Z03371671AGZU0W8II65W` — custom subdomain provisioning |
| `WHATSAPP_QUALITY_GATE_PHONE` | Org phone for strict WhatsApp proof (when token set) |
| `RAZORPAY_MODE` | `test` until live keys — **do not set live without rzp_live_* keys** |
| `SF2_ZONE_B_IMPLEMENTED` | **Not set** — healthcare/finance blocked by design |
| `SF2_ZONE_C_IMPLEMENTED` | **Not set** — government blocked by design |

## Phase status (honest)

- **Phase 0–1**: Shipped — vertical packs, strict gates, payments scaffold, mobile artifacts, AI/roles/push/inventory APIs.
- **Phase 2**: Shipped — legal pages, domain provisioner (Route53 CNAME for `*.zappora.co`), compliance audit logs, WhatsApp strict gate hook.
- **Phase 3**: Shipped — vertical governance, legal per vertical, account deletion, vertical quality gates

See `docs/SF2_PHASES_1_3_STATUS.md` and `docs/SF2_ROADMAP_EXECUTION.md`.
