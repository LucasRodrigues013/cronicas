# R36 — world simulation candidate
Author-approved direction: persistent world movement independent of protagonist. No story or existing immutable draft changes.

## Engine
Deterministic discrete-event clock; explicit entity/domain coverage (MODELED, UNKNOWN, NOT_APPLICABLE); scheduled actions with actor, cause, period, dependencies and atomic signed resource changes; immutable journal, replayable snapshot, read-only queries and previews. No wall-clock progress or paid service. The existing canonical closure validates simulation before SQLite mutation and stages journal/snapshot under canon/ in the same fast-forward Git publication. No configuration means inert, preserving old drafts and workflows.

## Demography and accelerated civilization
A count is not capacity. Known initial values need source-bound episode/line/anchor/hash; unknown is null. Population can only change via births, deaths or balanced origin/destination migration. Increases require known housing and services capacity. Production and research can accelerate independently through shorter approved schedules, greater throughput, automation, workforce, energy and resources; do not apply a blanket multiplier to population. Route throughput, travel time, cohort availability and maximum rates must be explicitly calibrated in the author-reviewed configuration. GÊNESE remains unrestricted by this model; legitimate narrative changes to capacity require a controlled source-bound model update, not arbitrary numerical replacement.

## Activation
1. Recover the real registry and baseline from canonical evidence, reconcile unknowns; do not reuse planning projections as actual census.
2. Calibrate rates, capacities, actors, routes and rules per entity; record approval and set config.json at canon/world_simulation with schema, baseline head reference, entities/coverage/metrics/evidence and rules. The schema is checked by validate(). No production seed is shipped.
3. For every new episode after activation, review quantitative claims with draft hash, source line, anchor, entity, metric and value in claims/<episode>.json. v1 checks structured claims against end-of-episode state; completeness and intra-episode observations still require editorial review. Never impose this on an already frozen preparation.
4. Run full CI, archive replay and independent review; deploy via existing pinned workflow policy only after D580 protection and operational validation. Never promote without real author choice.
5. Remaining: source-bound unscheduled interventions, controlled config migrations, baseline recovery, world coverage, semantic completeness and throughput calibration; current v1 rejects incompatible claims/config instead of silently inventing. No level 7 certification.

CLI: python -m worldroot.world_simulation --archive-root archive query --entity ID; preview --day N --hour HHhMM. Preview never advances world. Query reports model projection, not independently measured census. Journal and snapshot tampering fail replay.

Sources: Microsoft Azure Event Sourcing pattern (append-only, replay/snapshots, optimistic concurrency); US Census Bureau Components of Demographic Change (population balance); SimPy manual (discrete-event clock).
