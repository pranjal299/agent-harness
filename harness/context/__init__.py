"""Context management package (workstream: context). New features register middleware here."""
from harness.context import flags  # noqa: F401  (registers the context feature flags)
from harness.context import memory  # noqa: F401  (memory_folder middleware)
from harness.context import footer  # noqa: F401  (status_footer middleware)
from harness.context import repomap  # noqa: F401  (repo_map middleware)
from harness.context import userturns  # noqa: F401  (keep_user_messages middleware)
from harness.context import ruleguard  # noqa: F401  (rule_guard middleware)
from harness.context import heldvalues  # noqa: F401  (held_value_check middleware)
from harness.context import skilltrace  # noqa: F401  (skill_trace middleware)
from harness.context.manager import clear_old_results, compact, evict_episodes, manage, rehydrate_reads  # noqa: F401
