# Third-party notices

The source retains the original [ScientificAgent contributor notice](LICENSE). No external implementation or model weights are bundled. Model acquisition, installation, and use are separate from the project license.

- [LangGraph](https://github.com/langchain-ai/langgraph) is a separately installed runtime dependency with its [MIT license](https://github.com/langchain-ai/langgraph/blob/main/LICENSE).
- [LangSmith SDK](https://github.com/langchain-ai/langsmith-sdk) supplies the tracing context interface used to disable tracing for graph execution. Its license and the rest of the dependency graph retain their published terms.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) is an optional separately installed model server with an [MIT license](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE).
- [Gemma 4 31B Instruct model card](https://huggingface.co/google/gemma-4-31B-it) covers the reference model. Follow the terms shown for the exact weights or conversion you obtain.
- CompBio Skills is a separate release with its own licensing and source notices. Scientific manuals and other externally retrieved texts retain their source-specific rights.

The bundled operational skills retain their [original MIT contributor notice](skills/LICENSE), [source attribution](skills/ATTRIBUTION.md), and [third-party notices](skills/THIRD_PARTY_NOTICES.md). Scientific skill instructions remain in the companion repository.
