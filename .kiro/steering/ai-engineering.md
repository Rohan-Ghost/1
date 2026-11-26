---
inclusion: fileMatch
fileMatchPattern: "zappora-backend/agents/**,zappora-backend/sf2/**,zappora-backend/services/bedrock*"
---

# Zappora — AI Engineering Standards

## Agent Architecture (Verified)

- **Supervisor agent** (`agents/supervisor.py`): thin wrapper that calls `services/bedrock_service.py::invoke_agent()` with the user prompt. No prompt engineering logic in the supervisor — it passes through to the Bedrock Agent.
- **Bedrock Agents runtime**: the actual planning, IR generation, and frontend generation logic lives in Bedrock Agent prompts and action groups, not in the Python codebase.
- **SF2 distributed Lambdas**: each SF2 pipeline stage (`sf2-stage-planning`, `sf2-stage-ir`, `sf2-stage-frontend`, etc.) is a separate Lambda. The SF2 orchestrator (`sf2/orchestrator.py`) is a local-dev fallback only.
- **Domain expert prompts**: in `sf2/agents/` and `infra/bedrock-agents/` — these shape vertical-specific output.

## Agent Boundaries

- `agents/supervisor.py` must only call `services/bedrock_service.invoke_agent()`. No DynamoDB, no S3, no business logic.
- Bedrock invocation result is a raw string — always validate/parse structured output before using it downstream.
- SF2 stage Lambdas receive the full pipeline state dict and return `{"success": bool, ...}`. They must not mutate shared state outside their designated fields.
- Never invoke Bedrock from within a Razorpay webhook handler or payment flow — cost and latency are unacceptable there.

## Model Selection

- Current: Bedrock Agents with `SUPERVISOR_AGENT` agent ID (resolved from env `BEDROCK_AGENT_ID` or similar).
- Do not hardcode model IDs (e.g., `anthropic.claude-*`) in code — use environment variables.
- Do not switch models without evaluating: output quality on Zappora's vertical prompts, latency, cost per token, context window requirements.

## Retry and Cost Controls

- `services/bedrock_service.py` implements exponential backoff: base 1s, max 32s, max 6 attempts, 25% jitter.
- Retryable codes: `ThrottlingException`, `ServiceUnavailableException`, `ModelStreamErrorException`, `ModelTimeoutException`, HTTP 429/503.
- Non-retryable errors (e.g., `ValidationException`, `AccessDeniedException`) must fail fast.
- `sf2/runtime_budget.py` binds Lambda context to prevent overrun — always call `bind_lambda_context(context)` at handler entry and `clear_budget()` in finally.
- Maximum pipeline cost per run is not currently enforced programmatically — this is a gap. Do not remove the runtime budget binding.

## Structured Output Validation

- All Bedrock agent responses that feed into code generation or HTML output must pass through validation before use.
- HTML output: `services/html_completeness.py::validate_production_html()` — call before deploying any generated page.
- IR (Intermediate Representation): validated by `sf2/ir_builder.py` — do not skip this stage.
- Unresolved template placeholders (`{{...}}`) in output are a quality gate failure — detected in `sf2/quality_gate.py`.

## Prompt Injection Mitigation

- User prompts must pass `compliance/domain_packs.py::check_plan_upgrade_required()` before reaching Bedrock.
- This check blocks: blocked verticals (firearms, gambling, etc.), prompts requiring a higher compliance zone than the user's plan allows.
- Never pass prompt content verbatim into DynamoDB keys, S3 keys, HTML attributes, or shell commands.
- AI-generated HTML is sanitized by `services/html_completeness.py::finalize_production_html()` before deploy.

## Observability

- Each Bedrock invocation attempt is implicitly logged via CloudWatch Lambda logs (input tokens not logged — only success/failure and attempt count).
- Pipeline stage results are stored in the Step Functions execution history — this is the primary observability layer.
- Do not log full Bedrock responses to CloudWatch — they can be large and expensive.
- For debugging: use `scripts/fetch-sf2-log.py` or `scripts/fetch-sfn-output.py` to retrieve execution details.

## Human Approval Requirements

The following AI actions require explicit user approval before implementation:

- Changing Bedrock agent prompts or action group definitions.
- Switching the foundation model for any agent.
- Modifying the IR schema (`sf2/ir_builder.py` or `zappora-backend/sf2/ir-v1.json`).
- Adding new SF2 pipeline stages to the ASL definition.
- Changing the governance/compliance filter in `compliance/domain_packs.py`.
- Enabling any new Bedrock feature (Knowledge Bases, Guardrails) in production.
