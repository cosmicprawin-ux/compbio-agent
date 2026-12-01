# Windowed feature and cache identity

Bind model/checkpoint, sequence, input mode, extraction, dtype, tokenizer and window policy to the actual numeric artifact; structure-conditioned input additionally needs the structure identity. Compare the complete recipe and actual content hash/shape against a trusted receipt. A receipt match does not replace content validation.

Use explicit zero-based half-open windows with row count end-minus-start and one compatible feature width. Reject invalid bounds, duplicate windows, nonfinite retained arrays and uncovered residues. Combine overlaps by a declared rule (for example per-residue averaging) and return coverage counts alongside the reconstructed residue map. Windowed representations are not automatically full-context equivalents. No cache or merge API is bundled.
