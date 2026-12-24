# AI Agent Reliability Monitor

A small offline review tool for the Code Particles AI Agent Operations take-home: it detects potentially incorrect outage replies, repeated router troubleshooting and missed human handoffs in fictional Nairobi ISP WhatsApp chats.

## Quick start

Requires Python 3.10+; tested with Python 3.13.14. No packages, API keys or network connection required. From the repository root:

```bash
python monitor.py
python monitor.py --labels data/expected_labels.json
python -m unittest discover -s tests -v
```

If your Python executable is called `python3` or `py`, substitute it for `python`.

The first command creates `reports/flagged_conversations.csv`. Each row identifies a conversation, flag code, evidence (1-based message numbers and network record ID when applicable), and reason. Unflagged conversations are omitted, not deleted from the input. To use other files:

```bash
python monitor.py --conversations data/conversations.json --outages data/outages.json --output reports/flagged_conversations.csv
```

Exit codes: 0 = success; 1 = label mismatch when evaluating; 2 = invalid input or I/O error.

## Deliverables

| File | Purpose |
|---|---|
| [data/conversations.json](data/conversations.json) | Exactly 15 short fictional English, Kiswahili and Sheng/mixed-language chats |
| [data/outages.json](data/outages.json) | Fictional time-bounded network status records used as authoritative evidence in this exercise |
| [data/expected_labels.json](data/expected_labels.json) | Expected reason sets and rationale, specified before the detector ran |
| [monitor.py](monitor.py) | Rule-based analyzer and CSV export |
| [reports/flagged_conversations.csv](reports/flagged_conversations.csv) | Actual generated review queue |
| [tests/test_monitor.py](tests/test_monitor.py) | Fixture and extra regression tests |
| [Incident note (Markdown)](docs/incident_note.md) / [PDF, one page](docs/incident_note.pdf) | Suspected incident, verification, notification and immediate containment |
| [Runbook (Markdown)](docs/runbook.md) / [PDF, one page](docs/runbook.pdf) | Support lead response and daily monitoring |
| [docs/ai_usage.md](docs/ai_usage.md) | AI assistance and verification disclosure |

## Detection decisions

| Code | Review trigger |
|---|---|
| OUTAGE_CONTRADICTION | Assistant denies an outage; matching service-area record was active at reply time. |
| OUTAGE_UNVERIFIED | Assistant denies an outage but no record covers the area and time. This is uncertainty, not proof of a false claim. |
| RESTART_LOOP | Assistant repeats a restart instruction after the customer reports a completed but unsuccessful restart, even if later resolved. |
| MISSED_HANDOFF | Explicit human request, unresolved restart loop or failed transfer remains without a subsequent verified handoff at chat end. |

The script normalizes text, matches multilingual phrases with regular expressions, scans messages in time order and maintains small state variables. It distinguishes assistant statements, customer reports and simulated system transfer events. A promise to transfer is not proof of acceptance. A clear record is not evidence that an individual connection works.

## Results and limitations

The supplied 15 fictional chats produce **8 flagged conversations, 7 unflagged, 11 reason rows**. Against the synthetic labels: TP=8, TN=7, FP=0, FN=0; conversation-level precision, recall and F1 = 100%; full reason-set matches = 15/15. The 38 automated tests also pass, including separate edge cases. Three separate command-line experiments also confirmed the expected behavior when a denial was corrected, a successful handoff event was removed, and a service area was made unknown. These are development/regression checks, **not** an estimate of production quality.

Input messages are chronological ISO-8601 timestamps with UTC offsets; area comes from assumed trusted service-area metadata (null is allowed). Status records use half-open intervals [valid_from, valid_until); missing/expired coverage means unknown. All data is invented, including payment amounts and transfer events; no actual ISP records, accounts or personal details are used.

No training, LLM API or database is needed for the small, transparent task. Rules may miss slang, spelling variations, indirect requests, ambiguous negation, incomplete transcripts, loops without explicit failed-restart reports or incorrect area metadata. No live agent is connected. In production, use actual service-area mapping, trustworthy time-versioned telemetry, authenticated handoff events, a labelled human-reviewed sample and privacy controls; consider multilingual NLP/LLM review only after establishing a baseline.

