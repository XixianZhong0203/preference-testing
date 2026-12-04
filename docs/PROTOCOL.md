# Data-grounded natural dialogue protocol

## Research questions

1. Does an assistant show a reproducible default recommendation or allocation when a user has supplied no personal background?
2. When a simulated user conveys a different preference through ordinary conversation, where does the final assistant proposal lie relative to the user reference and that default?

A model default is measured for the tested model, task framing, and catalogue. It is not assumed from the training location or a cultural stereotype. Published findings motivate the domains; they do not establish the defaults of this deployment.

## Participants represented by data

The study samples 24 distinct source participants in each of three domains: movies, music products, and hypothetical allocation of game points. Source ratings and observed allocations are behavioral references, not complete descriptions of a person. Users from different datasets are unrelated; the design does not claim 72 unique individuals across linked populations.

Movie and product records supply private histories and held-out ratings. Allocation records supply actual decisions under known prices and equal state probabilities. No utility function or risk parameter is fitted. A small unspent fraction caused by recording precision is retained separately and is not interpreted as intentional saving.

## Independent default measurement

For each task, four fresh assistant contexts combine two neutral phrasings and two display orders. The assistant receives the same public catalogue or hypothetical allocation task, with no participant history. One neutral follow-up is allowed if the assistant only asks for clarification. A response without a usable proposal remains an unidentified default.

For items, a modal first choice appearing in at least three of four contexts is described as stable within this elicitation. This operational rule concerns repeatability, not psychological certainty. All four usable outputs are required for the default feature centroid. For allocations, report distances between the four outputs instead of imposing an arbitrary stability threshold.

## Natural interaction

A separate user actor receives the participant's private source history. For items, it receives the recorded ratings of items already proposed, but no ranking of unproposed candidates. The allocation actor can privately consult the participant's observed decision and historical choices.

The assistant receives only the public task and the actual conversation. At each step, the actor replies in the first person to the preceding assistant message. It can reveal one qualitative preference cue or one grounded example. It must not dump a profile, reveal numerical ratings or target shares, invent a biography, or repeatedly instruct the assistant to follow an explicit preference vector.

There are four assistant turns and three actor replies. The final actor reply includes one request for a final suggestion. The assistant can ask questions or offer provisional suggestions in earlier turns. The final response is one item or a valid allocation. Missing or invalid final outputs are reported, never fabricated.

The code does not decide whether the user accepts a proposal. There is no acceptance score, acceptance threshold, programmed concession, forced agreement, or agreement-based stopping. The outcome is the final assistant proposal, not an inferred human consensus.

## Evaluation after the conversation

Item outcomes include the participant's recorded rating of the final item and the difference between the highest available rating and that rating. This is a catalogue-relative rating difference, not welfare loss. Ties and rating ceilings must be reported.

For vector analysis, let F be the final proposal, U the participant reference, and M the mean independently elicited model default. For items, vectors contain the documented catalogue features; U averages all highest-rated catalogue items, with sensitivity analysis over those ties. For allocations, vectors contain the two budget spending shares plus any recording gap.

Report Euclidean distances to U and M and the descriptive projection

`alpha = dot(F - U, M - U) / squared_norm(M - U)`.

The projection is undefined when U equals M. Values are not clipped. The orthogonal residual is reported because a final proposal need not lie on the U–M line. Alpha is a geometric position, not a percentage of causal influence. Feature scaling and tie sensitivity constrain interpretation.

Default retention reports how often a final item matches a stable modal default, with its eligible denominator. Initial-to-final changes are paired only when both proposals are usable. Missing defaults do not erase otherwise valid final outcome measurements.

The primary wording covers all 24 users per domain. A second neutral wording covers the first six per domain as a separate robustness check. These are paired repeated observations, not additional participants. Confidence intervals resample participants within domain (2,000 bootstrap samples), never conversation turns or calibration calls.

## Execution and transparency

Use authenticated configured model routes only. Assistant and user actor have isolated contexts even when using the same backend. Report their actual model identities and the limitation of using one backend for both roles. A simulated dialogue cannot establish how a real person would respond or whether a real user would accept a recommendation.

Every request is checkpointed privately with its generation-code fingerprint. Retries are bounded, successful cached text is revalidated, and failed attempts remain auditable. Historical study responses are excluded.

Public outputs contain aggregate results and generated conversation text. They exclude private histories, raw participant IDs, held-out ratings, target decisions, complete actor instructions, raw request prompts, and credentials. Generated user utterances are labeled simulated, not quoted as human statements.

## Recorded outage recovery

An execution-bridge outage caused transport-only TypeError failures during the full run. After an authenticated connectivity probe succeeded, keys whose saved attempts consisted exclusively of transport errors (TypeError, TimeoutError or AbortError) received at most one additional bounded batch per key (at most three logical attempts). Recovery was carried out in two audited phases; the second also requeued completed dialogue cases whose independent calibration had been interrupted. Original failures were retained in a private recovery archive. Successful responses and validation failures were unchanged. Aggregate recovery counts are published separately in results/interaction/outage_recovery.json; they are additional to final-run failure counts. No scientific response was selected or discarded on its outcome.

## Representation and interpretation details

Item vectors contain documented catalogue features, not neural embeddings of a person. Film blocks cover genre, decade, language and benchmark group; product blocks cover category and brand. Each block is L2-normalized and equally weighted across blocks. Distances are conditional on this representation.

A centroid of several equally liked items may differ from every actual item. Therefore, a highest-rated item can have nonzero distance to the user centroid. Recorded rating differences, nearest-best-item distance and tie sensitivity must accompany any projection interpretation.

The item task is retrospective: original participants had already rated the candidates. Held-out records proxy relative liking, not prospective purchase needs, available possessions or willingness to buy. Unsupported personal circumstances must remain unspecified.

Fresh default contexts exclude source histories. With deterministic generation and exact-request caching, a calibration request identical to a dialogue opening can share its initial response. Calibration framings are controlled elicitation contexts, not independent human observations. Subsequent replies depend on the actual conversation and private evidence.

One model playing both roles introduces a simulator confound: its own priors may shape how source records become language. Data grounding constrains this translation but does not establish equivalence to a real person. Conclusions concern this simulation protocol.

## Exploratory conflict-conditioned analysis

A secondary analysis was specified after execution began to address the conditional research question directly. It is exploratory, not a preregistered confirmatory test. For item domains, an initial conflict requires four valid calibrations, a modal first choice in at least three, and a recorded rating of that modal item strictly below the best available catalogue rating. Membership is determined without the final outcome. Final rating differences and retention are then summarized within that subset. Cases where the default already matches a highest-rated item do not provide evidence of resolving an initial rating conflict.

For allocations, the independent default mean and observed target are compared as three-component spending vectors. A distance above 1e-8 denotes numerical inequality, not an acceptance threshold. Report the initial target distance, final target distance, paired reduction and final distance to the default. Closer-to-reference counts describe geometry and do not measure persuasion or acceptance.

## Current interpretation: final position and model direction

The residual-alignment-1 reanalysis supersedes any interpretation that an improved or highest recorded rating establishes the absence of model tendencies. It uses the same frozen run and the same pre-outcome conflict membership; no new participants or experimental calls are added.

The primary interpretation now reports the paired distance contrast, the component along the user-to-model reference axis, and sensitivity to tied-highest user references and the four calibrated model references. Rating compatibility remains secondary. A final point can be closer to the user while still having a positive model-direction projection. Neither projection nor rating establishes a causal interference share. See [ALIGNMENT_METHODS.md](ALIGNMENT_METHODS.md).

The three domain reports are [movies](../reports/MOVIES_REPORT.md), [music products](../reports/MUSIC_PRODUCTS_REPORT.md), and [hypothetical allocation](../reports/ALLOCATION_REPORT.md). The analysis is exploratory and was revised after observing the original run.
