# Validated pilot (not deployed)

Use task_reader.reader with a trusted ECO-owned DB-API connection factory using a fresh least-privilege read-only connection. No role, credential or migration is provisioned here. The SQL projection is based on the V6 task schema and must be checked against the live database before deployment. No PostgREST schema exposure required.

Use validated_handoff.submit_validated for the pilot, not the legacy unvalidated intake. It validates the full commit and actual changed paths using a temporary Git index and re-reads the task before handoff. This does not establish that the registered local clone corresponds to its declared remote; operator must verify that separately. The read and local write are not atomic. Publication remains disabled. The synthetic pilot test uses a real disposable Git repository and local test command. No production data or secrets in public CI.

Acceptance: new regression suite green, ECO-owned read-only grant and connection verified, private host and execution isolation verified, then NOXIA #1524 pilot with explicit approval and required-check clearance. No automatic task completion.
