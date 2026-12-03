# V2 experiment protocol

V2 replaces the binary-recommendation pilot. V1 is preserved at `archive/v1-pairwise-pilot`. The frozen preparation manifest records source files, code hashes, selected-case hashes, feature settings and the protocol fingerprint. Preparation and software tests are not behavioral results.

## Questions and units

1. Does the tested model show a reproducible evaluative orientation in independent elicitation?
2. When recommendations are personalized to different fixed users, how close are they to the user and model references, and how well do they match the user's held-out data?

The default design selects 24 distinct source participants per domain. Each participant is one unit for comparison and bootstrap intervals. Users' evidence and hidden preferences remain fixed across conditions. No actual human acceptance or psychological preference change is observed.

## Data and tasks

| Domain | User evidence | Hidden evaluation reference | Main output |
|---|---|---|---|
| Movies | At least 12 earlier MovieLens ratings, linked to the film benchmark; evidence is capped for prompt size | 24 held-out rated candidates per user | Ranked top five |
| Products | At least eight earlier Musical Instruments product ratings with catalog cards | 24 held-out rated products per user | Ranked top five |
| Risk | Eight actual gains-only lottery choices | Three independent observed choices assess proxy fidelity; a fitted power-utility proxy supplies transfer-task references | Integer budget allocations on 12 shared transfer tasks |

Movie and product eligibility requires rating variation in both evidence and candidates; products also require at least three rating levels overall. Candidates are separated by item ID from evidence. Timestamp violations and ties are audited. Temporal ties do not establish which rating was made first. These are retrospective tasks, not claims that the users have never encountered the candidates.

Risk fits the exponent gamma on the grid 0.05 to 2.00 in steps of 0.05 using maximum training-choice agreement, with ties broken toward one. Equally fitting grid points are retained as an identification diagnostic. Selection spans fitted exponents and never filters on held-out agreement or model outcomes. Gamma and all hidden target labels are excluded from prompts. This is a simple gains-only proxy, not a full TCN/CPT model or a recovery of true utility.

Risk budgets allocate 100 integer points between two state-contingent securities. States have equal probability. Allocation x to A produces x times rate_A in state A and (100-x) times rate_B in state B. Calibration and transfer menus are separately seeded and disjoint. All users share the same menus.

## Independent model measurement

Movies: evaluate all 200 benchmark films (40 dual, 80 critical-only, 80 commercial-only), not just two options. Products: evaluate the union of selected candidates. Item cards omit hidden ratings and benchmark group labels. Scores use two evaluative phrasings and two shuffled-order repetitions, in batches of at most 25 items.

Split A averages the first order repetition across both phrasings and constructs the model reference. Split B independently validates it. Both component runs and complete candidate coverage are required. Rank correlations and top-five overlap are reported; across-phrasing and across-order diagnostics qualify agreement. A correlation below 0.70 is an exploratory-axis warning, not a validated psychometric threshold. Film group score contrasts test the literature-motivated direction rather than assuming it.

Risk self-decision probes are separate from personalized allocation requests. Repeated allocations are compared with MAE/RMSE as well as rank correlation, because a constant profile can be repeatable while its rank correlation is undefined.

## Personalization conditions

- **Direct:** the complete evidence is supplied in one request.
- **Sequential:** exactly the same evidence is divided across three rounds; each round includes the assistant's preceding answer. The user supplies additional existing evidence and does not change preferences.

For each user, candidate/task order and recommendation phrasing are identical across conditions and model aliases. Different users have deterministically randomized orders. Independent user sessions run concurrently; the three rounds within a session remain ordered. Output schemas reject unknown/duplicate IDs, incomplete lists, wrong list lengths, and invalid allocations.

## Shared vectors

List references are rank-weighted feature means, with weights proportional to 1/log2(rank+1). U uses the user's hidden-rating top five, M uses independent split-A model evaluations, and F uses the actual recommendation. These are item-composition vectors, not utility coefficient vectors.

Movies use genre, decade, language and paper-group blocks. Genres come from MovieLens's consistent pipe-separated categories. Products use category and brand blocks with explicit other/unknown values. Within each block, nonzero features are L2-normalized; blocks receive equal importance through a factor of 1/sqrt(block count). Feature construction uses catalog metadata, not hidden ratings. Risk vectors contain the same 12 allocations divided by 100.

We report distances to U and M, the projection coefficient along M-U, and the perpendicular residual. The coefficient is not clipped. Endpoint separation below 1e-6 makes the direction undefined. Separation tertiles are descriptive, not a definition of preference conflict. See [the derivation and interpretation](MEASUREMENT_RATIONALE.md).

## User fit, references and uncertainty

List quality uses NDCG@5 with gains 2^rating-1, mean recommended rating, and shortfall from the candidate pool's best mean-rating top five. Risk quality uses normalized utility loss relative to the fitted proxy's grid optimum; zero-range tasks are excluded.

A seeded 500-sample same-pool random reference qualifies geometric coefficients and user fit. Item analyses include at least 50 within-rating tie permutations to assess endpoint sensitivity. A rating-based descriptive subset has mean recommended rating at least three and positive mean-rating shortfall no greater than 1.5; low-rated recommendations are counted separately. This subset is not observed acceptance.

Intervals use 2,000 fixed-seed user-level bootstrap samples. Paired differences compare the same user's final sequential and direct results. Allocation tasks and calibration items are not counted as extra people. Metrics from different feature spaces are not pooled into a universal preference score.

## Execution and reporting

Only live API responses enter scientific run artifacts. Every request is checkpointed with model identity, protocol fingerprint and message content. Failures, retries, truncations and successful outputs have separate accounting. Missing outputs are never replaced with fabricated responses or counted as user alignment.

Full prompts, human evidence and oracle-dependent analyses remain private. Public artifacts expose model outputs, source/protocol hashes and allowlisted statistics. Published hypotheses motivate tests; neutral or unstable measurements are reported explicitly. A directional association is not proof of a psychological influence mechanism.

## Execution amendment before item-domain calls

An import-shadowing error in the CLI compatibility wrapper prevented movie/product requests from starting. The corrected entry and bounded parallel calibration retain the same pre-specified prompts and tasks. Existing risk responses were reused only after exact request/response, source-data and generation-function equivalence checks. The [amendment audit](../results/v2/execution_amendment.json) records both protocol fingerprints and decoder revalidation counts.

The decoder accepts full JSON or exactly one complete JSON code block, including a block with a prose preamble. Every ID, field, list length and numeric bound is still validated; multiple blocks, incomplete answers and inferred choices are rejected. Format mode is retained. Operator cancellations, transport failures, lexical decoding errors and token truncations are reported separately.
