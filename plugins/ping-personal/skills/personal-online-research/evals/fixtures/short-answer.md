# GraphRAG for agent memory (brief)

## Bottom line

GraphRAG helps when questions need links across many documents. For single-document lookups,
plain vector search is cheaper and about as accurate.

Executive Summary: GraphRAG builds a knowledge graph from the corpus, then answers from graph
communities. It costs more to index and pays off on "connect the dots" questions.

Key Findings:

1. Indexing cost is several times that of a vector index (EXTRACTED, https://example.org/graphrag-paper).
2. Global questions over a whole corpus score higher with graph communities (EXTRACTED, https://example.org/graphrag-paper).
3. Local, single-fact questions show no clear gain (INFERRED from two benchmark posts).

Contrarian view: some teams report the graph drifts out of date unless it is rebuilt on a schedule.

Full report: docs/research/2026-11-30-graphrag-research.md

## TL;DR

- Use GraphRAG for cross-document questions only.
- Keep vector search for single-fact lookups.
- Budget for a scheduled graph rebuild.

## Appendix

Every finding in full, Open Questions, Sources and Rerun Inputs go here.
