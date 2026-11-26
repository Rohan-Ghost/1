# Pre-Deploy Guard Hook

## Trigger
Fires when a tool call or shell command contains deployment-related keywords.

## Watched Patterns

Commands containing any of:
- `aws lambda update-function`
- `aws amplify start-deployment`
- `aws cloudformation deploy`
- `aws stepfunctions update-state-machine`
- `cdk deploy`
- `scripts/deploy-`
- `scripts/sync-production-runtime`
- `git push`

## Action

HOOK_INSTRUCTION: Before executing any deployment command, verify:
1. The user has explicitly approved this deployment in the current conversation.
2. The active AWS account is `386441242657` (run `aws sts get-caller-identity --profile zappora` and confirm).
3. The git working tree is clean or the uncommitted changes are intentionally included.
4. For Lambda deployments: `SF2_QUALITY_GATE_STRICT` will be set to `true` in the deployment.
5. For `frontend/runtime/` changes: `PRODUCTION_RUNTIME_VERSION` has been bumped in both `web_deploy_service.py` and `production-runtime-loader.js`.

If any condition cannot be confirmed, STOP and ask the user to confirm before proceeding.

This hook is a safety net. It does not replace the requirement for explicit user approval documented in `.kiro/steering/change-management.md`.
