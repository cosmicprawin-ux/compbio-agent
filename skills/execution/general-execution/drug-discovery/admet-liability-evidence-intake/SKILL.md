---
name: admet-liability-evidence-intake
description: "Assemble a portable endpoint-level evidence contract for metabolism and safety-liability review from supplied assay files, predictions and public records, preserving context and unresolved gaps."
---

# Intake ADMET liability evidence

Use to collect and normalize evidence for research-stage metabolism and safety interpretation. This skill provides no predictor, toxicology engine or scheduler wrapper. It does not authorize paid services, model-weight downloads, new environments, remote jobs or clinical decisions.

Start with the user's files and existing source receipts. Read [evidence-contract.md](../../../../references/guide-9d934ba028271217.md) for the row grain and missingness policy. Keep originals immutable, assign stable evidence-row IDs and hash local inputs. Where evidence is missing, first reuse authorized local archived material. Acquire only necessary public documents under the current task's access and write permissions; record URL, retrieval time, exact version, rights and what was actually read. Authentication, ambiguous access terms or a paid boundary require stopping that acquisition, not guessing.

Map each row to exact structure/chemical state and parent/metabolite, endpoint, species/system, matrix, assay conditions and concentration basis. Keep original relation/value/unit beside any normalized value and explicit transformation. Never coalesce substrate, inhibition, induction, metabolic stability, clearance and toxicity into one score. Preserve every conflicting, invalid, censored and missing record with its reason; excluded rows remain auditable.

Return a reopenable evidence table plus source manifest, field/row validation receipt and a gap list. Report ready-for-interpretation, needs-context or unusable for the requested comparison per row or group; readiness here concerns evidence organization only. Pass the evidence contract to metabolism-and-safety-triage for scientific interpretation. Missing optional context should qualify the affected inference while preserving any supported single-endpoint report.

This skill is portable: accept explicit input/output paths and the authorized runtime rather than assuming a cluster, queue, Python environment or existing network connection. Follow the separate site policy when remote access is requested. Do not submit or cancel jobs or mutate source datasets as part of intake.

No engine, model, prospective agent benchmark, regulatory qualification or clinical validation has been performed.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/admet-liability-evidence-intake.md)
