<!-- Authored procedural guidance; cited sources retain their own rights. -->

# Evaluation contract

The output contract should be declared with the task and include enough numeric/status/source fields to check a useful artifact. Example: a sampling review can report frame count, window means, block-width SEMs, physical-time knowledge and equilibrium status. A citation review can report exact source/hash/locator/version/role plus whether the retrieved evidence supports the proposed statement. A ligand receipt can report atom count, declared chemical state, charge sum, mapping validity and native-run provenance.

A tool may reject a malformed input while still returning known input facts such as frame count. Preserve those facts so a final report can identify the rejected object; do not silently repair the input. Keep the checker independent from the model's phrasing and avoid grading a helper's output against itself.

For matched instruction comparisons, both arms must use identical tool implementation hashes. If tools or runtime packages differ by arm, label the result as a package-plus-tool comparison. Complete source entrypoints and their relevant linked sections are admissible; record exactly which material was supplied.

No automatic retry is the default for a frozen scored attempt. An environment-only retry can be justified when no model request completed and a bounded native diagnostic identifies a compatible runtime or placement. Preserve failed logs, source versions and the retry reason. A version-only CLI success does not prove that model loading or execution succeeds on that CPU.

Report valid plans, executed tools, valid final JSON, per-field checks, all-criteria task passes, source integrity and timing separately. Structured JSON can be well formed but scientifically wrong. A correct rejection is a positive test result when the input is intentionally invalid.

Capture queue/allocation/startup/model/tool/validation times separately when available. Longer method contexts can change latency; do not present that as an isolated hardware-speed comparison. One run per authored case is exploratory evidence, not an external or statistically powered benchmark.

When a model misroutes before the scientific tool executes, report that upstream interface failure separately. Do not interpret the missing downstream scientific answer as proof that the scientific instructions are wrong. A semantic-catalog follow-up should have separately frozen fresh tasks and retain the original scores, not repair or replace the scored attempt.

Use separate outcome fields for input validity, declared receipt consistency, archived/native execution evidence and full scientific release. An overloaded single status can conflate a conservative full-provenance judgment with a positive declared-receipt check. If the original scored contract was ambiguous, preserve its strict result and explain the limitation; do not relabel it after seeing the answer.
