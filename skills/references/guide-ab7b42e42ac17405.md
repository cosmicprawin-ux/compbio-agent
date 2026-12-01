<!-- Authored procedural guidance; cited sources retain their own rights. -->

# Portable evidence contract

Use a structured table or JSON with the fields required by the intended downstream use. Unknown or inapplicable values must be explicit rather than invented. These are locally authored contract fields, not a claimed universal file standard.

| Ledger | Required evidence for that use |
| --- | --- |
| Run and attempts | run/attempt/sample IDs, requested and attempted counts, seed, output existence/digests, parse/reconstruction/filter stage and reason, run termination status; unknown attempted count blocks an end-to-end validity denominator |
| Model and information | code/release/checkpoint identifiers and actual supplied hashes, resolved config, selection oracle and budget, conditioning type, exact conditioning files/digests, training/split/reference identifiers and known overlap; unavailable training data means leakage unassessed |
| Chemistry | source record and graph-state ID, authoritative graph provenance, components/bond orders, charge/isotopes/stereo, toolkit/version/state policy, exact/normalized keys with policy, duplicate-group membership; graph-only intake marks coordinates inapplicable |
| Coordinates | conformer/pose ID, parent graph ID and atom map, finite 3D coordinates, units, receptor/pocket state and digests, original frame and each directed transform, chain/residue mapping, cofactors, constraint selectors and preserved atoms; unsupported metal/covalent chemistry is flagged |
| Stages and scores | generation/reconstruction/relaxation/scoring/redocking stage IDs and parent links, raw and processed artifacts, endpoint/name/units/direction/method, native rank, retrospectively selected rank separately, missing/failure/tie policy |
| Receipt | aspect-specific accepted/rejected/unknown status, exclusions and remaining denominator, supported next use, blocked downstream comparisons, artifact hashes and immutable source locations |

Do not require a checkpoint field for a human-authored enumerated design; mark model fields inapplicable and retain the enumeration/source rule. A valid graph-only file can be complete for chemical-state grouping while incomplete for docking-pose review. Mixed files may yield a complete ledger with individual failed records; never describe that as universal successful molecular readback.

Transforms must state units, source/destination and vector convention. For example, a declared row-vector candidate-to-reference transform is `X_ref = X_candidate @ R + t`; it must be derived from appropriate receptor correspondences and checked as a proper rigid transformation before pose comparison. A known centering translation alone is insufficient if the pocket was also rotated or reordered. Do not assume origin zero or atom index identity.

Chemical symmetry maps need graph and stereochemistry justification. A permutation that is numerically bijective can still swap chemically inequivalent atoms; a graph match can still ignore forbidden stereochemistry. Do not reuse an arbitrary lower-RMSD permutation as chemical approval. Changing a tautomer/protonation state can create a new intended graph state and must remain linked to its parent, not silently merged into exact-state equality.

A successful job exit establishes process completion. Artifact identity, parsed chemical state and any geometric or scientific acceptance require their separate evidence. Published model metrics are source context, not the observed result of this intake.
