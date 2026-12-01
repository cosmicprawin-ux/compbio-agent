# Contributing

Choose the repository that owns the change. Scientific methods belong in [CompBio Skills](https://github.com/cosmicprawin-ux/compbio-skills). Agent behavior, general execution procedures, and Palmetto guidance belong here.

1. Use an isolated Python environment and run `python -m unittest discover -s tests -v`.
2. Describe the task, expected behavior, and evidence for the change. Keep examples synthetic and portable.
3. When changing a tool's scope or effects, update its interface documentation and regression coverage.
4. For skill changes, follow the [skill contribution guide](skills/CONTRIBUTING.md), refresh affected hashes, and run the paired library checks.
5. Preserve contributor and third-party notices when adapting material. Update the relevant catalog pin deliberately when adopting a revised skill release.

Keep credentials, local configurations, session transcripts, raw job records, model weights, and source-document copies out of contributions.
