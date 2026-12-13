# ADR-0051 — stop-only local UI and isolated optimization

Status: accepted user direction, implemented on feature branch only, physical validation open. See [implementation and test plan](../rev.2/fb-stop-only-ui.md).

User no longer uses local voltage selection or LED mode patterns and explicitly requires separate branch, merge only with explicit permission. Remove short/long press state and LED pattern timing to save Flash. PA3 immediate software STOP with remote disarm and release qualification; no MCU reboot or latched fault clear. PA2 steady during normal states, off during boot/LIMIT/fault. Retain telemetry mode/fault classification, voltage regulator and safety limits. Reject removing local STOP or relying on axon for safety. Prior local voltage-selection and physical LED pattern decisions superseded only on this candidate; rev-2 remains unchanged until approved. No new GPIO, threshold or hardware changes.
