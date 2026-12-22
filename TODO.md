# TODO

## Trusted runtime binding MVP

- [x] Add RFC 8785 contract and normalized-argument digests.
- [x] Bind reviewed and observed contracts before retaining exact callables.
- [x] Validate normalized Python arguments against Tool Contract JSON Schema.
- [x] Enforce declared resource patterns before policy evaluation.
- [x] Dispatch only through the immutable bound registry.
- [x] Add security-negative tests for contract drift, runtime set drift,
  invalid arguments, resource drift, unsupported callables, and policy denial.

## Next milestones

- [x] Publish cross-language JCS golden vectors and verify them in the Python
  runtime and an independent Node.js implementation.
- [x] Define and verify signed request-bound approval tokens in the experimental
  `BoundTool` path.
- [x] Define and emit hash-chained, optionally signed execution receipts for
  pre-dispatch, completion, denial, and binding-failure outcomes.
- [x] Replace `InMemoryReplayGuard` with an atomic SQLite cross-worker replay
  guard and token revocation API.
- [x] Add a resume-safe JSONL receipt sink with an explicit verified checkpoint
  and fail-closed behavior after checkpoint persistence uncertainty.
- [x] Add the framework-neutral fail-closed adapter boundary for an external
  receipt collector.
- [x] Add experimental authenticated delegation chain, audience, nonce, expiry,
  scope attenuation, and bounded SQLite fan-out.
- [x] Bind configured deployment/workload identity to delegation keys and
  verify the signed delegation transport boundary with durable replay state.
- [x] Move runtime circuit-breaker counters out of caller signals into shared
  SQLite state and block `BoundTool` dispatch after real tool failures.
- [x] Add shared SQLite rate/concurrency admission and a propagated
  kill-switch check before `BoundTool` dispatch.
- [x] Enforce explicit project/workspace scope at the `BoundTool` boundary,
  bind it into requests/receipts, compare signed claims, and deny authority
  conveyed through filenames, package metadata, or natural-language messages.
- [x] Propagate explicit project/workspace scope through the shared
  `GovernanceGate`, decorators, LangChain, and CrewAI wrappers.
- [x] Add a durable SQLite workspace/message store with mandatory scope,
  recipient filtering, bounded JSON payloads, and revision tracking.
- [x] Add a signed, scope-bound cross-agent message envelope with sender-key
  binding, exact recipient checks, freshness, payload limits, and replay
  protection; sender metadata in the scoped store remains non-authenticating.
- [x] Add an AutoGen execution wrapper over the public `BaseTool` path and
  verify scope propagation and deny-before-dispatch in the compatibility job.
- [x] Add the local `OutcomeAcceptanceGate`: a task may reach `SUCCESS` only
  when every declared acceptance criterion has verified evidence; timeout,
  interruption, blocked, approval-pending, and partial states remain
  non-success outcomes.
- [x] Add a first-class public Agent Contract validator for owner, goals,
  forbidden actions, action levels, approvals, stop conditions, data access,
  and failure mode. Its stateless compatibility check cross-checks policy and
  Tool Contract declarations without becoming an authority store.
- [x] Add a governance coverage checker and CI failure for known sensitive
  tool paths that bypass `BoundTool` or the shared governance gate. Keep the
  source inventory explicit and fail closed on missing or ambiguous evidence.
- [x] Add an adversarial conformance suite for spoofing, poisoned messages,
  authority conveyed by filenames/tool output, receipt tampering, delegation
  fan-out, runaway retries, and partial execution after interruption.
- [x] Define a protocol-neutral MCP `tools/call` contract/conformance fixture;
  production gateway, credentials, and tenant routing stay outside this repo.
- [x] Add portable OpenTelemetry correlation hooks; hosted collection and fleet
  analytics stay outside this repo.
- [ ] Evaluate an OSS A2A contract/conformance fixture only after the public/
  commercial boundary is reviewed.

## Commercial/private scope

- [x] Add a public, business-neutral Process Contract format and validator for
  end-to-end stages, handoffs, evidence, outcomes, metrics, and forbidden
  shortcuts. It remains a portable declaration, not a hosted workflow engine.

Commercial capabilities are developed in the private control-plane repository
and are intentionally omitted from this public roadmap. Public work may add
portable contracts, local reference implementations, and conformance fixtures
for those boundaries, but not the managed product itself.

## Mail Hub case study

- [x] Verify case study, seven synthetic policy cases, full suite, links and sanitized evidence.
- [ ] Owner review of local branch; publication/merge requires a separate decision.

## 2026-12-22 · DOCS-REFRESH

- [x] Align README, SECURITY.md and runtime binding documentation with
  v0.11.0. Verified on a9af5e5 with Python 3.14.3. The README CLI example
  passed 7/7 cases and local links resolved. Full pytest passed 599 tests
  with 3 optional integrations skipped (AutoGen, CrewAI, LangChain).
- [x] Documentation pushed and remote verified at 54e2c81 on
  `codex/registry-refresh-20261222`; no merge.

## MCP-LOCAL

- [x] Expose only bound synchronous Python tools through SDK discovery and
  invocation. Verify stdio allow/deny, normalized resource enforcement,
  redacted failures, receipt handling and compatibility without the extra.
  2026-12-22: Python 3.11 + MCP 2.4.0: 603 passed, 3 skipped, 84.49%
  coverage. Core without SDK: 599 passed, 4 skipped. Lint and required
  check inventory passed. Published to codex/registry-refresh-20261222
  at 2891f9a; no merge or independent review.

## MCP-ONBOARDING

- [x] Make the synthetic example self-testing from a clean wheel installation
  plus the example files. Verify allow, denial, invalid input, startup errors,
  resolver failures and SDK-free core. Preserve the existing stdio command.
  2026-12-22, based on 2891f9a: 610 passed / 3 skipped with Python 3.11
  and MCP 2.4.0; 603 passed / 4 skipped without MCP. Clean-wheel example
  passed 4/4 outside the checkout. Wheel and sdist passed twine check.
  Reviewed for public scope on `codex/registry-refresh-20261222`.
  Merged via PR #39 at 427c4f9 after removing two stale Ruff suppressions
  in 981e702. GitHub Actions passed 9/9 on PR run 51076982637 and 9/9
  on main run 51077291812. No independent review or package release.

## RELEASE-0.12.0

- [-] Release the optional MCP adapter from reviewed main via the protected
  tag workflow. Verify PyPI hashes, provenance, CLI and MCP in clean environments.
  Preflight: lint passed, 610 tests passed with 3 optional skips, 84.53%
  coverage. Wheel and sdist validated. Clean wheel: 5/5 CLI and 4/4 MCP cases.
