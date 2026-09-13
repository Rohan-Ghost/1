# Zappora SLA & SLO Framework

**Design targets** (Scale tier). **Not a customer contract** until measured and signed.

## Service Level Objectives

| SLI | Target | Measurement |
|-----|--------|-------------|
| Tenant API availability | 99.9% monthly | API Gateway 5xx + Lambda errors |
| Health endpoint p95 latency | < 800 ms | k6 + CloudWatch |
| Config endpoint p95 latency | < 1200 ms | k6 + CloudWatch |
| Deploy success rate | >= 98% | Step Functions `sf2-production-deployment` |

## Before publishing SLA to sales

1. Run `scripts/load-test-k6.js` with live tenant — must pass thresholds
2. Run `scripts/load-test-tenant-apis.ps1` on Launch/Growth/Scale gateways
3. Deploy `scripts/setup-slo-dashboard.ps1` and observe 30 days
4. Legal review of Enterprise SLA appendix

## Honest positioning

- Launch/Growth: best-effort uptime, no published SLA
- Scale: design capacity per `config/plan-architecture.json`
- Enterprise: custom measured SLA in contract only
