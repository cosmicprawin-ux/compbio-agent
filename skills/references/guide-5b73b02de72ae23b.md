# Manifest, indexing and shard checks

Require unique nonblank string task IDs and an explicit ordered manifest. Hash a declared canonical serialization of the ordered row contents; preserve that order and serialization/version with the receipt. A filename or array row number alone is not task identity.

For indexed selection, declare zero- or one-based indexing, reject out-of-range/noninteger indices and verify the selected task ID plus expected manifest digest. For deterministic shards, declare shard count/index and membership rule; reject invalid/empty ambiguous parameters, duplicate assignment and omitted rows. Reconcile the union/disjointness of shards with the original ordered manifest. No scheduler or array-dispatch helper is provided.
