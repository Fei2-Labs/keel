# Memory management SOP

Before writing durable memory:

1. Confirm the information came from successful tool-backed evidence.
2. Reject volatile session-only values.
3. Prefer patching existing files over broad overwrite.
4. Promote only what a future agent would not quickly rediscover.
5. Add an L1 pointer only when a new durable topic appears.
