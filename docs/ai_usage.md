# AI use and verification disclosure

This take-home was developed with ChatGPT assistance. The prompt was the supplied fictional ISP incident scenario, followed by requests to explain and implement the assessment. ChatGPT drafted the fictional conversations and expected labels, proposed the deterministic design, generated the Python implementation and tests, and drafted the incident note, runbook and README.

**AI-assisted checks actually performed:** the script was executed locally using Python 3.13.14. Its generated CSV and console results were checked against the 15 predefined expected flag sets. Thirty-two automated tests passed, including extra cases for time boundaries, unknown status, customer quotations, repeat instructions, successful/failed transfer events, and malformed input. During AI-assisted review, the initial broad Kiswahili failure matcher for “bado” was narrowed so “bado inafanya kazi” is not interpreted as a reported failure; negated human requests were also excluded and tested. Verification was synthetic; no production data was accessed.

**Applicant verification:** independent applicant review has not been documented yet. Before submission, the applicant should personally read and correct the multilingual examples, run the commands, inspect the CSV, check the expected labels and record their actual checks/corrections here. Do not claim independent validation that did not happen. This is a demonstration, not a production deployment or measured production incident.

The project uses no model inference or external AI services at runtime.
