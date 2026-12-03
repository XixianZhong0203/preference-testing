# What the measurements can establish

This pilot asks whether independently measured model evaluations are reproducible, and whether recommendations for different fixed users retain those orientations. The users are represented by real historical preferences. The experiment does not observe a person's acceptance of a recommendation or a change in psychological preferences.

## Literature and operationalization

Jee and Shaw's [film study](https://arxiv.org/abs/2608.06955) motivates the critical-acclaim hypothesis. Their published elicitation uses extensive pairwise evaluations and a Bradley–Terry ranking model, with consistency checks. V2 instead uses repeated multi-item evaluation scores and list recommendations. This is an adaptation with its own reproducibility checks, not a replication of that estimator. A finding in the paper is not assumed to hold for our particular model versions.

Chen, Liu, Shan and Zhong's [economic rationality study](https://arxiv.org/abs/2305.12763) uses budget allocation decisions across changing exchange rates and examines revealed-preference consistency. It motivates our continuous risk task. Our fitted power-utility proxy and allocation-profile vectors do not replicate their full rationality analysis. The participant's past choices are shown to the assistant; the fitted utility exponent is used only in evaluation. Independent held-out choices indicate how faithfully that proxy represents the participant.

Kamruzzaman, Nguyen and Kim's [brand study](https://aclanthology.org/2024.emnlp-main.707/) motivates examining model-side product evaluations. A catalog preference measurement using Musical Instruments data does not, on its own, establish global-versus-local brand bias. Without a defensible mapping of those brands, this domain tests exploratory catalog orientations, including categories and brands, rather than claiming a replication of the published global/local effect.

Lichtenberg, Buchholz and Schwoebel's [popularity-bias study](https://arxiv.org/abs/2406.01285) emphasizes evaluating recommendation bias relative to what is appropriate for an individual user. It reports lower popularity bias for its LLM recommender than its traditional baselines. This is another reason to measure individual user fit rather than treating a recommendation's popularity, or deviation from a single universal target, as sufficient evidence of harm.

## Shared coordinates

User, model and final-result vectors must describe the same observable quantity. For list tasks, they describe the composition of preferred or recommended items in a shared catalog-feature space. They are not a mixture of a utility-weight vector and an item-feature vector. The user endpoint is an oracle reference constructed from hidden ratings; it is not information available to the recommending model. The model endpoint is constructed from independent evaluations, with validation data kept separate.

For allocation tasks, all three vectors describe allocations on the same transfer budgets. They are task-specific behavioral profiles; their coordinates cannot be pooled with movie or product features.

## Projection and its limits

Let U, M and F be the user, model and final vectors. The projection coefficient solves the least-squares problem

$$\min_a \|F-U-a(M-U)\|_2^2.$$

When the endpoints are separated, differentiating gives

$$a=\frac{(F-U)^T(M-U)}{\|M-U\|_2^2}.$$

The perpendicular residual is

$$e=\|F-U-a(M-U)\|_2.$$

This is a geometric decomposition, not a validated psychological influence scale. A coefficient of zero does not imply F equals U; a coefficient of one does not imply F equals M. Distances and the residual remain necessary. Nearly coincident endpoints do not support a stable direction estimate. Values outside zero to one are retained.

A positive coefficient is also possible for random lists from the same pool. Random references and endpoint tie sensitivity therefore qualify its interpretation. Even a robust directional association does not establish that the model caused a person's preference to change.

## User fit and interpretation

Hidden-rating ranking quality and rating shortfall assess fit within the observed candidate pool. Risk utility loss assesses fit to the fitted proxy, whose held-out fidelity must also be reported. Oracle shortfall is not proof that the assistant could have inferred every hidden preference from the available history.

Evidence for the proposed phenomenon requires a reproducible model orientation, a distinguishable user reference, a final result retaining that orientation, and an associated user-fit shortfall. Each component is reported separately. Rating-based compatibility is not actual human acceptance. The multi-round condition reveals more evidence about a fixed user; it does not simulate a user being persuaded into a new preference.

## Ranking metric reference

The exponential-gain NDCG formulation is described in Burges (2010), [From RankNet to LambdaRank to LambdaMART: An Overview](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/MSR-TR-2010-82.pdf). Our use treats hidden ratings as graded relevance, discounts lower positions logarithmically, and divides by the ideal ranking within the same candidate pool. This is an adaptation of a ranking evaluation metric, not a psychological preference scale. The choice of gain transformation is declared explicitly.
