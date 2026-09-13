/**
 * Zappora tenant API load test — k6 golden-path scenarios.
 *
 * Usage:
 *   k6 run scripts/load-test-k6.js \
 *     -e TENANT_ID=your_tenant \
 *     -e API_BASE=https://a98tu4d6c9.execute-api.us-east-1.amazonaws.com/api/v1/apps \
 *     -e API_KEY=optional
 *
 * SLO targets (Scale tier design):
 *   - p95 latency < 800ms on health + config
 *   - error rate < 1%
 *   - availability >= 99.9% over 30d (measured via CloudWatch, not this script alone)
 */
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const errorRate = new Rate('errors');
const healthLatency = new Trend('health_latency_ms');
const configLatency = new Trend('config_latency_ms');

const tenantId = __ENV.TENANT_ID || 'tenant_demo';
const apiBase = (__ENV.API_BASE || 'https://a98tu4d6c9.execute-api.us-east-1.amazonaws.com/api/v1/apps').replace(/\/$/, '');
const apiKey = __ENV.API_KEY || '';

export const options = {
  stages: [
    { duration: '30s', target: 10 },
    { duration: '1m', target: 25 },
    { duration: '30s', target: 0 },
  ],
  thresholds: {
    errors: ['rate<0.01'],
    health_latency_ms: ['p(95)<800'],
    config_latency_ms: ['p(95)<1200'],
    http_req_failed: ['rate<0.01'],
  },
};

function headers() {
  const h = { 'Content-Type': 'application/json' };
  if (apiKey) h['X-Tenant-Api-Key'] = apiKey;
  return h;
}

export default function () {
  const base = `${apiBase}/${tenantId}`;

  const healthRes = http.get(`${base}/health`, { headers: headers(), tags: { name: 'health' } });
  healthLatency.add(healthRes.timings.duration);
  const healthOk = check(healthRes, {
    'health status 200': (r) => r.status === 200,
    'health body ok': (r) => {
      try {
        return JSON.parse(r.body).status === 'ok';
      } catch (_) {
        return false;
      }
    },
  });
  errorRate.add(!healthOk);

  const configRes = http.get(`${base}/config`, { headers: headers(), tags: { name: 'config' } });
  configLatency.add(configRes.timings.duration);
  const configOk = check(configRes, {
    'config status 200': (r) => r.status === 200,
  });
  errorRate.add(!configOk);

  const servicesRes = http.get(`${base}/services`, { headers: headers(), tags: { name: 'services' } });
  errorRate.add(servicesRes.status !== 200);

  sleep(0.5);
}

export function handleSummary(data) {
  const p95Health = data.metrics.health_latency_ms && data.metrics.health_latency_ms.values['p(95)'];
  const errRate = data.metrics.errors && data.metrics.errors.values.rate;
  const passed = (errRate || 0) < 0.01 && (p95Health || 9999) < 800;
  return {
    stdout: JSON.stringify(
      {
        tenantId,
        apiBase,
        sloDesignTarget: '99.9% availability, p95<800ms health',
        measured: {
          p95HealthMs: p95Health,
          errorRate: errRate,
        },
        passed,
        note: 'Passing this script is required before publishing SLA numbers to sales.',
      },
      null,
      2
    ),
  };
}
