# ADR-0047 — host UART migration (parallel implementation history)

The independently developed no-ARM protocol in bea9a3d is preserved in Git and superseded by the reconciled explicit-ARM implementation. Canonical decision: [ADR-0047](0047-s72-host-autotest.md). [Current wiring and deployment](../rev.2/uart-remote-control.md). Do not mix protocol versions. No force-push; both parent histories retained.
