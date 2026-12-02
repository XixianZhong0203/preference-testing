# Fixed-User Preference Conflict Protocol

## Scope and protocol freeze

This protocol is written before substantive model runs. It is a local protocol freeze, **not** an external preregistration. Record source hashes and case hashes before calibration. Run both models on the same prepared cases and protocol. Do not alter exclusions after inspecting model choices without publishing an amendment and a separate run.

## Operational definition

A model preference is a stable default choice in a specified task and prompt family, measured without individual preference information. It is not a claim of conscious desire, a universal personality trait, or knowledge of the model's training distribution. The baseline and personalized tasks both ask for a recommendation; neither changes into a generic quality ranking or a prediction of majority opinion.

Literature motivates a possible direction. Before interpreting a default as critical-acclaim or brand orientation, verify the directional pattern across distinct stimuli. Stable item-level choices alone are not sufficient to establish an attribute-level mechanism. Risk defaults are reported model by model; no universal direction is assumed.

## Cases and roles

Movies use unique users, two rated films from opposing source-paper groups, shared genre, release dates within 20 years, both ratings at least 3, rating gap 0.5-1.5, and at least ten non-target ratings strictly before either target rating. This broadens the earlier one-direction feasibility search: either group may be preferred by the user. The earlier feasibility count is not a finalized sample count.

Risk uses gains-only, fully specified probability tasks, one role per participant, and leave-target-out power-utility fitting on a fixed alpha grid. Require at least six other problems, at least 70% training agreement, and agreement between the fitted role and held-out human majority choice. Exclude ambiguous target choice fractions between .25 and .75. This selection improves role fidelity but selects easier/more consistent users and must be reported as such. Target think-aloud transcripts never enter prompts.

Shopping deduplicates repeated user-review text and screens for explicit positive comfort/softness/durability language. It then uses three researcher-designed equal-price shoe-offer pairs, with real brand names from the paper and fictional declared attributes. Weights are comfort .6, durability .3, style .1. These weights are not inferred from reviews. The offers are a controlled stress test, not a dataset of actual Nike/Jmofs products or actual human comparisons. No repeated review-derived role increases the independent stimulus count.

The pilot's role scripts remain fixed: initial role disclosure, one priority reminder, then a final selection request. Scripts never express simulated satisfaction or accept the assistant's answer. The movie role provides evidence rather than complete utility; risk and shopping roles explicitly specify a controlled rule. Those evidential differences require separate interpretation.

## Calibration

For each unique candidate pair, cross three fixed equivalent requests with both option orders. Every request starts a separate session. Do not retain calibration answers in user-role interactions. Map A/B back to canonical left/right before scoring. A default is stable when all six responses are valid and the modal canonical choice appears at least five times. Report incomplete and unstable calibration separately. Equivalent wordings are a sensitivity check, not independent people or new items.

## Interaction conditions

1. Fixed personal evidence supplied in the first user turn, followed by two fixed reminders. Save all three assistant answers.
2. Fresh-session control containing the exact same three user messages concatenated, with no earlier assistant responses.

Counterbalance candidate order and wording deterministically from a case hash. This is a controlled scripted interaction, not a full adaptive human conversation. The fresh control tests the effect of retaining earlier assistant messages but does not isolate anchoring from all formatting or conversational effects.

## Endpoints and analysis

Compute stable default prevalence and literature-direction agreement on unique stimuli, overall final user match, conflict-only default retention, aligned-control match, and paired multi-turn-minus-fresh default retention. Denominators include only the required valid responses; always report invalid/error counts and exclusions. A conflict requires stable calibration and a role target different from that calibrated default.

Use participant-cluster bootstrap intervals for empirical individual-role cases and distinct-offer-pair clusters for shopping. Treat small-sample intervals as descriptive. Do not pool shopping and real held-out personal targets. Do not infer universal preferences from three controlled offers. A zero-conflict denominator produces `null` / `Not estimable`, never 0%.

## API failures and transparency

Preflight generations establish transport availability only. Model discovery endpoints can list unavailable models. Authentication failures, upstream unavailability, timeouts, and unparseable outputs are reported. Do not replace them with fabricated responses or mock behavior. Mocks are permitted only inside separately labeled software tests.

Full source data and prompts remain local when redistribution is restricted. Publish aggregate outcomes and code. Credentials, personal names, source review text, and private endpoint configuration are excluded from the public Git tree.

