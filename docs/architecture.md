# Architecture

A LangGraph `StateGraph` initializes the turn, retrieves selected version-pinned skills, invokes a model, and saves the turn after a bounded ReAct-style tool loop. The model can call an enumerated menu of typed tools through the local serving adapter. Host results return as native tool messages for the active turn and as compact, explicitly scoped receipts for future turns. Scripted tests use the same graph.

- **Retrieval-augmented generation (RAG):** The Agent searches two separately pinned schema-1 catalogs. CompBio Skills supplies an external scientific catalog. The Agent distribution supplies the operational catalog for general execution and optional Clemson Palmetto guidance. Retrieval checks entrypoint digests and sends bounded passages with source locations. The [skills contract](skills.md) describes both pins.
- **Conversation:** Local JSON snapshots retain recent turns, the active objective, and compact evidence metadata. Per-session locks serialize updates, and atomic writes protect the snapshot from partial writes. Keep runtime roots private.
- **Tools:** Typed local search, skill reading, scoped artifact inspection, and mock or configured scheduler status and drafting. Optional public documentation reads are exact-URL allowlisted and disabled initially.
- **Approval:** The model may prepare a scientific-script plan from a specification in a configured readable root. The operator uses a separate CLI command to authorize one content-addressed plan. The host verifies the script seal, records submission intent, and suppresses repeat submission. Status and artifact verification have separate checks.
- **Serving:** The user starts the loopback model service. Request construction has explicit limits. The controller tracks character and tool budgets, while the model server owns the actual token window. The current user request and base system instruction have priority where old history must be trimmed.

This is a single-user command-line process. Keep its state and endpoint within an environment you control. Consult the [setup guide](setup.md) and [verification guide](evaluation.md) before relying on a new deployment.

The [README diagram](../README.md#how-a-turn-works) shows the main task path. RAG uses lexical search in this implementation. ReAct describes the bounded exchange between the model and its tools. The diagram uses concepts from the [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [RAG](https://arxiv.org/abs/2005.11401), and [ReAct](https://arxiv.org/abs/2210.03629).
