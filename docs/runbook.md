# Runbook — outage misinformation / repeated troubleshooting

**Owner:** support lead. **Partners:** network operations (NOC), AI/integration engineer, queue owner. **Trigger:** verified false outage denial, repeated failed restart, or customer unable to reach a human.

## Respond

1. **Open incident:** record start time, affected areas/languages, agent version, example redacted chat IDs and assigned owner. Notify NOC, engineering and support queue owner.
2. **Check evidence:** compare assistant replies with time-matched NOC records for the correct service area; inspect lookup failures and cache age. Review conversation state and confirmed/failed handoff events. Never infer "no outage" from missing data.
3. **Contain immediately:** suppress unverified denials, acknowledge known incidents, stop repeated restart instructions after failure, route explicit requests or unresolved loops to staffed support. Verify the receiving queue accepts the transfer; use an approved alternate channel if unavailable. Retain unaffected safe flows.
4. **Handle affected customers:** correct misinformation, prioritize unresolved chats, provide verified status and realistic updates without promising restoration times or handoff success that cannot be verified.
5. **Recover:** reproduce failures, fix the cause or roll back a verified suspect change, replay normal and failure cases in all three language styles, and check routing end to end. Gradually restore automation after lead/NOC approval. Monitor the next 24 hours for recurrence; reopen if failures recur. Document cause, timeline and action owners.

## Daily checks (suggested initial guardrails)

| Monitor by area, language and agent version | Suggested action |
|---|---|
| Verified false denials / verified sampled outage denials | Any confirmed contradiction: investigate/contain immediately. |
| Unverified denials / all reviewed denials; outage lookup errors/stale responses / all outage lookups | Any unsupported denial: review; repeated errors or baseline spike: notify NOC/engineering. |
| Restart-loop chats / reviewed troubleshooting chats | Any repeat after reported failure: inspect state and escalate unresolved cases. |
| Missed handoffs / reviewed chats with a handoff trigger; queue failures / transfer attempts | Any unresolved miss or failed transfer: contact queue owner and use approved fallback. |
| Human review queue backlog and oldest pending case | Escalate if exceeding the team's agreed service level. |

Review counts **and** rates; zero denominator means N/A. Audit a daily sample of flagged and unflagged chats for false positives/negatives and language gaps. Adjust thresholds to real traffic, support capacity and service levels. Keep raw customer logs access-controlled; report only necessary evidence.
