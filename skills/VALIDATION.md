# Validation

From the Agent repository root, run the offline skill checks with the companion scientific checkout:

```console
python3 scripts/validate_skill_libraries.py --scientific-root ../compbio-skills
```

These checks cover skill identity and hashes, source and navigation records, workflow membership, and documentation links across the two repositories. Use `compbio-agent verify-skills` to verify runtime loading. See [qualification](QUALIFICATION.md) for evidence limits.
