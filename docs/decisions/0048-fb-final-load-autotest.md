# ADR-0048 — final FB headroom and guided load test

13.12.2026. Accepted user direction: Rpar220k replacing measured1030k (270k unavailable); Rlim470/R0=10k unchanged, expected ideal upper15.103V not guaranteed hard limit. Installation confirmation closes stage1, successful supervised14.5V unloaded archive without serious anomalies closes stage2. Future battery ceiling14.2V; MCU bench14.5V/trip14.8V unchanged. No OVP bypass or15V command. Only previously used self-reducing-current heating strips, one then two parallel; separate guided host tests, automatically recognize load transitions, no manual ACK per cycle. Host-side test only, no AVR change. Retain fail-safe tests and rated/independent load constraints. Proposed operational details in [completion plan](../rev.2/fb-completion-plan.md). Operator must supervise, independently measure current and ensure rating; no guaranteed fast safety protection. Installation, software implementation/CI and physical load tests pending.

Implementation candidate be4363f: host LOAD <ceiling_mv> <1|2>, Qt Load autotest config, automatic prompts and telemetry phase/cycle/countdown, separate -load.jsonl/HOLD/summary in ZIP. MCU UART packet grammar and firmware unchanged. Estimated current guard6A, negative<-0.5A, estimated100W, measured interval peak>=14.7V, invalid data, RX/TX error, unexpected load change, timeout, fault/lease loss cause STOP; these do not replace independent protection. 20min thermal dwell integrated into last two-strip cycle (starts first HOLD, last15s continuous HOLD). Software and physical verification pending.

Load autotest software: [CI49148948257](https://github.com/naked-singularity/charge-05/actions/runs/49148948257) PASS on be4363f (39 Python, 5 Qt, C, exact v5 traces/models, AVR 3916/4096 B Flash and 75/256 B SRAM, unchanged firmware). Expanded four-voltage one/two-strip full-sequence test 8156796 [CI49149120185](https://github.com/naked-singularity/charge-05/actions/runs/49149120185): Python regression step PASS, remaining CI pending at documentation time. No physical load-test verification. Update OPI bridge and GUI together; no MCU reflash. Rpar220k installation and post-change auto14.5V still pending.

Stages1/2 CLOSED: user confirmed nominal220k installation and [post-change autotest](../measurements/2026-12-13-s72-220k-145v-autotest.md) passed31/31. Actual 15V ceiling/loaded qualification not established. Stage3 fail-safe and guided loads remain open.

Stage3 CLOSED by user acceptance; [fail-safe report](../measurements/2026-12-13-s72-220k-failsafe.md). Recorded evidence and limitations preserved. Next stage4 loads, stage5 thermal, stage6 closure.

First physical guided one-strip test [passed](../measurements/2026-12-13-s72-220k-one-strip-load.md): 12 cycles, 4.155A peak estimate, worst sag−126mV/overshoot+93mV, max REHOLD1.937s, no faults/errors. Two-strip/thermal pending; no change to guards.

**Superseded host limits:** [ADR-0049](0049-rev2-105w-10a-envelope.md) replaces6A/100W guard with10A/105W; loaded test ceiling14.2V and all MCU voltage safety limits unchanged. Old-guard stop [recorded](../measurements/2026-12-13-s72-two-strip-6a-stop.md).

[Stage4 accepted](../measurements/2026-12-13-s72-220k-two-strip-power-limit.md): nine two-strip cycles through13.5V complete; one-strip14.2V already passed. Expected power stop at14.2V is not FB fault, not full-cycle pass. Stage5 thermal and stage6 closure remain.

Stages5/6 accepted: [thermal report](../measurements/2026-12-13-s72-220k-thermal-dwell.md) and [intermediate baseline](../rev.2/fb-intermediate-baseline.md); user requests separate future tuning. No claim of measured temperatures or fixed-target hot release, no production qualification.
