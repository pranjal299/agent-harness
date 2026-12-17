"""Tool layer. Importing this package registers the tool-layer feature flags and middleware
(strict_schema, tool search variants). See docs/proposals/tools-*.md for the eval evidence."""
from . import batch_budget, broker, receipts, denials, diagnostics, edits, egress, errors, focus, ledger, mcp_caps, mcp_config, mcp_events, mcp_lint, mcp_resources, mcp_skills, patch, paths, pipes, policy, redact, rescue, result_fields, search, shaping, spotlight, bound, strict, tables, taint, timeouts, retry, breaker, error_steps, xref, jsonsql, undo, dedup  # noqa: F401  (registers flags + middleware)
