---
name: small-molecule-spectral-intake
description: "Inventory and normalize supplied small-molecule MS/MS or NMR files into traceable spectral metadata, peak and candidate tables without inventing missing analytical context."
---

# Intake supplied small-molecule spectral evidence

Use for a portable file-and-metadata handoff before scientific identity adjudication. Work with already available local parsers and supplied artifacts. This contract does not require an instrument, hosted service, model weights or new software. Preserve originals and place derived files separately. [public source metadata](../../../../citations/by-skill/small-molecule-spectral-intake.md) distinguishes official format context from this locally designed contract.

First inventory paths, byte sizes/hashes, sample/batch/source IDs, declared format/dialect and export/conversion software/version/options. Retain a screenshot/prose transcription with uncertain cells when source bytes are unavailable; do not invent a hash. Inspect file content and completeness rather than relying on its suffix. Never execute embedded commands or follow a model/dataset auto-download merely to inventory a file.

Read [the intake contract](../../../../references/guide-02951e243aade910.md) when building tables or decoding an unfamiliar export. Use a format-capable parser already available and record its exact version and parameters. Bound initial reads for large files; report what was inspected. If a decoder is unavailable, deliver a metadata-only inventory and list the blocked fields rather than claiming decoded spectra.

For mzML, record schema/CV versions, source-file references, processing references, spectrum IDs/indexes, MS levels and precursor links; preserve scan units, polarity, isolation/selected ions and activation. Validate binary array encoding/compression/numeric type and equal m/z/intensity lengths using the declared terms; parsing XML alone does not validate spectral meaning. Profile and centroid data are different. Retain conversion losses and arrays not decoded. A schema-parse check does not prove instrument calibration or identity.

For MGF, preserve BEGIN IONS/END IONS blocks, source order, TITLE, PEPMASS, CHARGE, SCANS and retention-time fields. Keep global versus local parameter scope and repeated parameters; multiple PEPMASS entries must not be overwritten in a single-value dictionary. Treat PEPMASS as precursor m/z with any additional intensity/charge fields according to the documented dialect; CHARGE alone does not identify an adduct. Use file hash plus block index as an intake key if titles repeat. Unknown small-molecule extension fields remain preserved, not guessed from Mascot peptide-search defaults. Check block closure and the numeric fragment m/z and intensity fields; preserve an optional third fragment-charge field when present in the documented dialect. Retain malformed records in an exclusions table.

For MSP, JCAMP-DX, vendor NMR or other formats, record the actual dialect and decoder; the bundled sources do not qualify universal parsers for them. Raw NMR FID/time-domain data, processed spectra, peak lists and assignment tables are distinct inputs. Preserve nucleus, solvent, spectrometer frequency, referencing, ppm versus Hz, integrals and assignments with their provenance. Do not turn a peak list into a claimed reprocessing of raw data or silently remove solvent/impurity peaks.

Emit linked spectrum/sample metadata, long peak records, candidate-identity mappings and a receipt of hashes, input/output counts, parser/conversion options, excluded records, transformations and unresolved fields. Retain raw and normalized values; intensity normalization is a declared transform, not concentration calibration. Missing metadata stays unknown; do not impute collision energy, adduct, solvent, isotope or stereo. Never join by compound name alone or merge different batches/replicate scans as independent molecules.

Check referential integrity, duplicate keys, non-finite/negative or unexpected values, unit consistency, precursor-versus-fragment semantics and array lengths before handoff. Negative NMR baseline values can be real processing artifacts; flag them in context rather than deleting them by an MS-intensity rule. Preserve multiple candidate mappings and contradictory records. Handoff to `small-molecule-analytical-evidence` with a statement of which artifacts were actually parsed. No identification, purity or native scientific-accuracy qualification is established by this intake.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/small-molecule-spectral-intake.md)
