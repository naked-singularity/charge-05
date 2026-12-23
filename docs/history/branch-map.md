# Charge-05 branch map

| Branch | Role |
|---|---|
| `main` | Default branch: Rev.2 in development, not a release. |
| `archive/rev-1` | Frozen Rev.1 snapshot at `3072a54ce6eb338c549a0317d32cd94135458877`. |
| `rev-2` | Main development line for Rev.2. The Axon and CV/HOLD experiments are not merged here. |
| `checkpoint/fb-v5` | Frozen FB reference at `c66f295f98156bbb69812b52686e562642e972e3`; same commit as the original dated branch. See the [baseline and test scope](../rev.2/fb-intermediate-baseline.md). |
| `axon-supervisor` | Pre-surrogate supervisor: Axon owns the timed profile; ATtiny retains fast feedback, local CC/CP and bounded SET/STOP. See [the original supervisor decision](https://github.com/naked-singularity/charge-05/blob/3a5e9cd782eec4530c75490372d00e18199ab3dc/docs/decisions/0059-axon-supervisor-experiment.md). |
| `axon-batterry` | First-parent continuation of `axon-supervisor`; adds virtual battery and PA5 fixture work. The merge also retains the full historical integration lineage. |
| `feature/s72-cv-hold-filter` | Temporary branch directly based on `axon-batterry`. Only the CV/HOLD voltage-filter experiment is added; physical verification is pending. |

## Retired branch tips

Annotated tags retain the exact original tips; `git show <tag>:<path>` recovers original files or evidence. Retirement does not mean code was enabled elsewhere.

| Former branch | Archive tag | Original tip |
|---|---|---|
| `feature/axon-battery-surrogate` | `archive/axon-battery-surrogate` | `c083a7807513ef75f3037be3cff996e001261cc3` |
| `feature/axon-supervisor` | `archive/axon-supervisor` | `3a5e9cd782eec4530c75490372d00e18199ab3dc` |
| `feature/axon-battery-integration` | `archive/axon-battery-integration` | `b796c58` (latest local tip; includes remote `62491bd`) |
| `feature/uart-lean-v3` | `archive/uart-lean-v3` | `ae56766b20dbbd5843fab2df52a9b76e0bd761c1` |
| `feature/adaptive-v5` | `archive/adaptive-v5` | `82b30dda87a6d7eef0e5a4bb1024b03fe45e4a1f` |
| `feature/map-feedback-next` | `archive/map-feedback-next` | `ce918e2951760abd876668d7ffa453997e4a0352` |
| Original CV/HOLD filter base | `archive/s72-cv-hold-filter-original` | `b5fa425af3bb25e93c280381bd58b335e746d05f` |

## Float disposition

The C Float kernel in `archive/map-feedback-next` is retained as an isolated host-tested experiment and behavioral reference, not enabled firmware. The archive preserves `docs/decisions/0058-charge-profile-kernel.md`, `docs/rev.2/charge-profile-kernel.md`, `include/s72_charge.h`, `test/host/test_s72.c` and `docs/measurements/2026-12-14-s72-map-feedback-load-thermal.md`. The scoped load/thermal report does not qualify Float or battery charging. The numeric profile fixtures are not operating settings; activation would require a separate decision and hardware gates. This reorganization authorizes no hardware changes, new limits or live tests.
