# Proposal: hybrid deterministic-first routing and lifecycle consent

Status: draft proposal  
Related review: [img2threejs PR #195 independent comprehensive review](https://github.com/img2threejs/img2threejs/pull/195#issuecomment-7249569060)

## Summary

Adopt a **hybrid deterministic-first architecture** for routed img2threejs workflows:

1. deterministic local routing is the canonical routing authority;
2. host-model reasoning is optional advisory evidence for genuine ambiguity;
3. lifecycle consent is a positive, provider-independent user grant;
4. measured paid-provider accounting remains separate from unmeasured host effort;
5. Jev, Tripo and any future paid providers remain explicit opt-in integrations, never hidden requirements or silent fallbacks.

This proposal is a design document, not a claim that the architecture is implemented.

## Background

An independent review of the coordinated routing PRs found useful infrastructure progress: synchronized pins, provisioning evidence, strict decision journals, strong Jev consent controls and no confirmed laundering path from routing-only host authority into lifecycle or paid authority.

The same review also found that the current design cannot yet support an ordinary no-Jev/no-Tripo end-to-end lifecycle:

- default host-model routing is intentionally routing-only and cannot complete children;
- the alternate no-account lifecycle path tries to prove absence of Jev credentials through the installed Jev plugin, so a default installation without Jev fails closed before a lifecycle decision;
- host answer usage is self-reported, while a hard per-request token ceiling treats cache/context input as ordinary input; in one measured host attempt, a real answer exceeded the fixed 64,000-token request ceiling;
- production terminal completion requires deeply reviewed host-supplied policy factories that are not currently shipped as an operable user path;
- the Jev-outage fallback needs a stronger recipient/network disclosure boundary before it can be treated as consented use of bound images;
- realistic multi-round manual workflows can exceed the current one-hour object/attestation lifetime.

The full evidence and blocking findings are in the linked review comment. This document focuses on the alternative design.

## Problem statement

The current architecture conflates four separate concerns:

1. **routing** — deciding which plugin or generic base owns an object;
2. **advisory judgment** — asking a model for semantic or visual evidence when deterministic facts are insufficient;
3. **consent** — the user's explicit permission to disclose evidence to a model/provider and, separately, to spend money;
4. **lifecycle authority** — permission to make build-strategy, quality-review, repair and completion decisions.

Because these concerns are coupled, a routing mechanism becomes either too weak to complete the lifecycle or too broad to be a safe default. Token accounting also becomes misleading when unmetered host effort is forced into paid-provider token semantics.

## Goals

- Ordinary users can route and complete supported local workflows without installing Jev, configuring Tripo, or using a paid provider.
- Explicit user-supplied facts such as route intent, expected output and object role are used deterministically before any model consultation.
- Model assistance remains available across ordinary AI hosts through a low-common-denominator transport.
- Consent is positive, purpose-scoped, image/evidence-bound, expiring and revocable.
- Paid-provider usage is measured and enforced; host-advisory effort is represented honestly when exact usage is unavailable.
- Deterministic build gates, provenance approval, screenshot/readback gates, terminal authority and visual acceptance are not weakened.
- The design remains usable when MCP support, token telemetry, elicitation or local-image access differs across hosts.

## Non-goals

- Replacing visual reconstruction judgment with deterministic heuristics.
- Treating a routing decision as build, render, terminal or visual acceptance.
- Inferring CS2 identity, artwork rights, paint seed/float or rig/animation intent from names or image similarity.
- Making MCP mandatory or assuming all hosts expose equivalent capabilities.
- Weakening Jev's explicit paid-call or image-disclosure consent.
- Pretending local same-user consent files are proof against malicious same-UID automation.

## Proposed architecture

### 1. Deterministic router as canonical routing authority

Introduce a versioned deterministic router. Its inputs are typed local facts:

- explicit route or domain intent;
- expected output kind;
- object proposals and declared roles;
- dependency and eligibility facts;
- machine-readable route-card constraints;
- explicit user choices when ambiguity exists.

The router emits a decision record containing at least:

- input digest;
- candidate set and eligibility outcomes;
- selected rule;
- rejected candidates and reasons;
- unresolved facts;
- whether user input is required;
- whether optional advisory evidence was considered.

A plausible versioned route-card extension is shown here only as an illustrative direction, not as a final schema:

```json
{
  "schema": "img2.route-card.v2",
  "owner": "example-owner",
  "outputKind": "3d",
  "deterministic": {
    "explicitIntents": ["example-domain"],
    "requiredFacts": [],
    "excludedFacts": [],
    "requiresAuthoritativeClassification": false,
    "priority": 100
  }
}
```

Recommended policy direction:

- an explicit route wins only when the candidate is eligible;
- explicit 2D output admits only a 2D owner;
- rig/animation intent is required before character routing;
- enclosed scene-container evidence may admit interior routing when constraints and dependencies match;
- CS2 requires explicit domain or authoritative-classification evidence, never a file-name heuristic;
- otherwise the generic base remains the conservative local default;
- multiple plausible non-generic owners produce typed `needs-user-input`, not a forced model guess.

Object proposals are declared inventory, not proof of completeness. Missing-object detection, crop selection and semantic quality remain advisory evidence or explicit user facts.

### 2. Host-model reasoning as optional advisory evidence

The host model may still answer visual or semantic questions, but only when deterministic facts are insufficient or the user explicitly requests model assistance.

Advisory questions should be small and typed. The system should ask only for missing facts rather than resending the entire conversation or workspace context. Where admissible, image evidence should be cropped, downscaled or replaced by derived evidence according to explicit privacy and quality rules.

Model output is evidence or advice. It does not mint authority, does not prove consent and does not override deterministic eligibility, provenance, visual or terminal gates.

### 3. Positive provider-independent consent authority

Replace the negative design of proving that the user has no Jev account. Missing credentials, missing plugin files, provider failure or refusal to log in are not proof of no account and are not authority to use another model.

Instead, the user makes a positive grant such as:

> use provider/model X for purposes Y, evidence hashes Z, budget B, expiry E and revocation generation G.

Introduce a separate versioned authority, for example `host-lifecycle-v1`, for build-strategy, quality-review, repair and completion decisions. Do not widen existing routing-only grants and do not silently migrate prior grant versions.

Enrollment can use a capability ladder:

1. host-native approval where the host exposes one;
2. a local browser/user-consent page showing exact disclosure and a nonce;
3. a portable user-run command for CLI users;
4. a future remote signed grant where stronger non-repudiation is required.

The implementation must state honestly that local user consent is evidence of a user action, not isolation from malicious same-UID automation.

### 4. Honest accounting separation

Use distinct accounting vocabulary:

- `chargedTokens` — measured usage for a real paid provider;
- `usageKnown:false` — exact host usage unavailable;
- informational self-reported usage — not settlement evidence;
- deterministic advisory bounds — rounds, question count, payload bytes, image bytes, wall-clock time and cache-aware cost.

Do not store placeholder zeros or estimates as measured usage. Do not require exact host token telemetry when the host cannot expose it. If a hard ceiling is enforced, express it in units the system can actually enforce.

Paid-provider reservation-before-dispatch, ambiguous-paid-attempt handling and no automatic retry should remain unchanged.

### 5. Universal file transport plus optional host adapters

Keep a canonical decision-transport schema independent of transport:

- question batch;
- nonce;
- context digest;
- image/evidence manifest;
- answer;
- usage-known flag;
- cancellation and error reason.

The file transport remains the conformance reference because ordinary hosts can read and write files. Add helpers that generate worklists, validate answers and merge incremental responses so hosts do not hand-edit fragile JSON.

MCP or callback servers may be optional accelerators where a host supports them. They must not be mandatory. If a callback server itself calls a paid provider, that server is a provider integration and must use the same explicit consent and measured accounting rules as any other paid provider.

### 6. Fallback disclosure boundary

Any outage fallback that exposes bound images or derived evidence to a separate executable, service or network endpoint requires explicit consent naming:

- recipient/provider or executable identity;
- network or endpoint intent;
- exact evidence classes or hashes;
- purposes;
- TTL and revocation behavior.

Fallback execution should use an environment allowlist rather than broad inheritance. Verify/use races must either be closed where feasible or documented as an explicit residual same-user limitation. The fallback must never become the primary no-Jev path.

### 7. Gates remain unchanged

Routing and consent simplification must not weaken:

- source/provenance approval;
- deterministic geometry and build gates;
- screenshot capture and readback;
- reference/render comparison;
- native terminal authority;
- plugin terminal acceptance;
- visual acceptance;
- paid-provider image disclosure and spending consent.

A route decision, even deterministic and properly consented, is never acceptance or delivery.

## Migration plan

### Phase 0 — stop overclaiming

- Label existing host-model mode as routing-only.
- Document the current no-Jev lifecycle limitation exactly.
- Add CI preventing harness/core/plugin pin drift.
- Add tests for clean installations with no Jev plugin, no TTY and no Tripo configuration.

### Phase 1 — truthful authority and accounting

- Add a versioned host lifecycle authority independent of Jev installation.
- Split measured paid usage from host advisory effort.
- Reject or explicitly mark placeholder/unknown usage.
- Preserve current journal chaining, consent equality checks, context digests and reservation semantics.

### Phase 2 — deterministic router v2

- Extend route cards with machine-readable constraints in a versioned schema.
- Emit deterministic rule traces.
- Preserve read-only verification of prior routing decisions.
- Shadow deterministic decisions against existing model/Jev decisions on a labelled corpus and publish mismatch categories.

### Phase 3 — consent authority implementation

- Implement private, atomic, revocable consent storage independent of any provider plugin.
- Add no-TTY-capable enrollment through the capability ladder.
- Bind consent to purposes, evidence hashes, model/provider, workspace/run where applicable, budget and expiry.

### Phase 4 — transport adapters

- Keep file transport as the reference implementation.
- Add optional MCP/callback adapters only after capability negotiation.
- Keep decision semantics identical across transports.

### Phase 5 — validation and rollout

Roll out behind an explicit router/schema flag. Make deterministic routing the default only after compatibility evidence exists. Keep explicit host-advisory and Jev paths for at least one release.

## Minimum validation matrix

Before release qualification, run real-entrypoint tests for:

- clean default setup with no Jev plugin and no TTY;
- no Tripo configuration;
- explicit generic-object routing;
- explicit CS2 routing with authoritative domain evidence;
- explicit 2D routing;
- enclosed-interior routing;
- rig-intent character routing;
- ambiguous multi-candidate input producing `needs-user-input`;
- unknown host usage without fake zero measurement;
- consent revocation mid-run;
- crash after a paid-provider reservation;
- changed image or evidence hash;
- attempted scope escalation from routing into lifecycle;
- unconsented paid-provider dispatch;
- fallback recipient or network mismatch;
- child creation/completion, build, render, screenshot capture/readback and applicable terminal/visual gates.

After merge/tagging, repeat installation through the normal release path rather than a PR-checkout-only path.

## Alternatives considered

### Keep the current host-answer-file protocol as primary authority

This is the most compatible transport, but it is manually orchestrated, cannot prove who answered, cannot measure usage and must not become consent. It should remain a fallback/evidence transport, not the canonical routing authority.

### Deterministic-only routing

This gives the best offline behavior and reproducibility, but cannot cover all semantic visual judgment. Unresolved semantic evidence should remain `needs-input` or `missing-evidence`, so deterministic-only routing is necessary but not sufficient for the whole lifecycle.

### MCP/callback-first routing

This can provide the best host UX where supported, but host capability is uneven. It also introduces new local IPC/trust-boundary complexity. It should be optional, not required.

### Require Jev for lifecycle decisions

Jev has strong paid-call machinery, but requiring it contradicts the no-Jev product goal and couples local routing to a paid/provider-specific installation.

### Bare CLI flags as consent

A flag written by the same agent is not meaningful user interaction by itself. It may be evidence in a same-UID threat model, but must not be represented as strong consent.

## Open questions

- Which enrollment channel should be the first supported no-TTY consent path: host-native approval, local browser consent or portable user-run command?
- How expressive should deterministic route-card constraints become before the schema turns into an overly complex DSL?
- Which Character qualification evidence is sufficient before character routing is machine-enabled rather than merely display-warned?
- Should cache-read/context tokens ever be priced for host advisory work, and if so, how can that be represented without pretending they are measured paid tokens?
- What renewal/continuation mechanism can support multi-hour workflows without weakening consent binding or auditability?

## Recommendation

Proceed with the hybrid deterministic-first design. It directly addresses the measured failures without weakening the strong consent, provenance, terminal or visual gates that the current implementation already gets right.
