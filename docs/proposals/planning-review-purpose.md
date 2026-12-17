# Proposal: add "review" to ModelRequest.purpose

`critic_review` sends a separate request with no tools and its own system prompt. It sets `purpose="review"` so adapters, cost reports and the SimModel can tell it apart from act/compact/subagent calls. The field is a plain string today, so nothing breaks, but the documented set in harness/types.py should list it, and cost reports should group it with sub-agent usage (the critic charges `agent.sub_usage`, uncached, because it does not share the main prompt prefix).
