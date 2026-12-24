# Incident note — incorrect outage replies and restart loops

**Status:** reported; root cause unconfirmed. **Scope:** WhatsApp support, Nairobi home internet, since last week (scenario). Customers may receive false reassurance and remain offline without effective escalation. Severity should be assigned from actual customer impact; treat ongoing misinformation and blocked handoffs as urgent.

## Suspected causes and confirmation

| Hypothesis | What to check |
|---|---|
| Stale outage cache, API errors or errors treated as clear | Match denial timestamps and service-area IDs to authoritative network operations (NOC) incident history. Inspect tool payloads, cache age, timeouts and fallback decisions. |
| Incorrect location resolution or unsupported generated response | Replay English/Kiswahili/Sheng queries and compare account service-area mapping, API results and final text. Check deployments/config changes since last week. |
| Lost troubleshooting state, weak escalation policy or failed ticket routing | Inspect restart action history across turns, handoff trigger logs, queue acceptance events and failures. Reproduce a failed restart and an explicit human request. |

Sample real complaints and unaffected chats, redact personal data, preserve relevant logs and record impact by area, language and agent version. The synthetic monitor demonstrates how to find candidates; it cannot confirm the real cause.

## Notify and contain

Notify the support lead (incident owner), NOC/network operations (outage truth), AI/integration engineer (agent logic and tools), and human support/queue owner (routing and capacity). Give the incident owner confirmed examples, timestamps, scope and current uncertainty; agree on customer updates.

First, disable unsupported definitive outage denials: when lookup is missing/stale/ambiguous, say status cannot be verified and route appropriately. For a reported failed restart, stop repeating the same instruction and move to human support; honor explicit human requests and verify acceptance. If routing fails, expose the approved alternate support route, not a false transfer promise. Keep safe billing flows enabled if unaffected; roll back a suspect recent change if evidence supports it.

## Recovery

Replay multilingual regression cases against a corrected configuration; check live samples and NOC matches after a limited rollout. Restore automation only when status lookups and handoffs are verified, with an owner monitoring recurrence. Record timeline, cause once proven, corrective actions and owners.
