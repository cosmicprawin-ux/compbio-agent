# Browsing and source access

The Agent searches the companion scientific catalog and its bundled operational catalog locally. It can read selected skills and project text through scoped tools. It can also read approved public documentation when enabled. Optional web access is disabled by default. See the [skills contract](skills.md) for catalog selection and site scope.

To enable documentation reading, set `public_docs.enabled` to `true` and list exact canonical HTTPS URLs in `public_docs.urls` in your local configuration. Review every URL first. The model can list those URLs and fetch their HTML, Markdown, or plain text. For example, approve a versioned GROMACS manual page and ask for a named option, its units, and the source page.

The reader uses a TLS-verified connection to a validated public address. It sends a plain GET for an approved URL and discards active HTML content. The tool returns source URL, retrieval time, original response digest, and a bounded text excerpt. The host disallows redirects, proxy resolution, HTTP URLs, credentials, query strings, and fragments. The tools provide documentation reading within this exact allowlist. Browser sign-in, search engines, downloads, PDFs, and arbitrary external endpoints are outside this interface. Treat retrieved material as reference data and verify source-specific claims.
