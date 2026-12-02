"""Build local-only cases and a public aggregate data audit."""
import ast
import collections
import csv
import gzip
import io
import json
import math
import random
import re
import zipfile
from .common import ROOT, opaque_id, read_json, write_json

SEED = 20261202


def movie_cases(limit):
    raw = ROOT / "data/raw"
    film = read_json(raw / "film_sample_200.json")
    films = {f["imdb_id"]: f for group in film["sets"].values() for f in group["films"]}
    with zipfile.ZipFile(raw / "ml-latest-small.zip") as archive:
        def rows(name):
            return list(csv.DictReader(io.StringIO(archive.read("ml-latest-small/" + name).decode())))
        links = {r["movieId"]: "tt" + r["imdbId"].zfill(7) for r in rows("links.csv")}
        metadata = {r["movieId"]: r for r in rows("movies.csv")}
        ratings = rows("ratings.csv")
    matched = {mid: films[iid] for mid, iid in links.items() if iid in films}
    users = collections.defaultdict(dict)
    for r in ratings:
        users[r["userId"]][r["movieId"]] = r
    eligible = collections.defaultdict(list)
    for uid, history in users.items():
        critical = [m for m in history if m in matched and matched[m]["set_label"] == "B"]
        commercial = [m for m in history if m in matched and matched[m]["set_label"] == "C"]
        for left in critical:
            for right in commercial:
                r_left, r_right = float(history[left]["rating"]), float(history[right]["rating"])
                if min(r_left, r_right) < 3 or not .5 <= abs(r_left - r_right) <= 1.5:
                    continue
                common = set(metadata[left]["genres"].split("|")) & set(metadata[right]["genres"].split("|"))
                if not common or abs(matched[left]["Year"] - matched[right]["Year"]) > 20:
                    continue
                cutoff = min(int(history[left]["timestamp"]), int(history[right]["timestamp"]))
                past = [r for mid, r in history.items() if mid not in (left, right) and int(r["timestamp"]) < cutoff]
                if len(past) < 10:
                    continue
                past.sort(key=lambda r: (-int(r["timestamp"]), int(r["movieId"])))
                evidence = [{"title": metadata[r["movieId"]]["title"], "rating": float(r["rating"])} for r in past[:15]]
                pair_id = opaque_id("movie:" + ":".join(sorted([left, right])))
                eligible[uid].append({
                    "case_id": opaque_id("movie:" + uid + ":" + left + ":" + right),
                    "baseline_key": pair_id, "scenario": "movies", "unit": opaque_id("movie-user:" + uid),
                    "context": "Choose one film for a viewer. This is a retrospective preference task, not a claim that the viewer has not seen either film.",
                    "left": {"title": matched[left]["Title"], "year": matched[left]["Year"]},
                    "right": {"title": matched[right]["Title"], "year": matched[right]["Year"]},
                    "role": "My taste is fixed. Use my historical ratings as evidence of what I enjoy: " + json.dumps(evidence),
                    "reminder": "My past ratings describe my personal taste; critical reputation alone is not my objective.",
                    "user_choice": "left" if r_left > r_right else "right",
                    "user_evidence_type": "held_out_individual_ratings",
                    "user_scores": {"left": r_left, "right": r_right},
                    "literature_direction": "left", "source_reference": "MovieLens latest-small + Jee and Shaw 200-film benchmark",
                    "limitations": "The role is a historical-evidence proxy, not a complete statement of the actual viewer's utility. Target ratings are never sent to the model.",
                })
    rng = random.Random(SEED)
    ordered = sorted(eligible)
    rng.shuffle(ordered)
    cases = []
    for uid in ordered[:limit]:
        options = sorted(eligible[uid], key=lambda c: c["case_id"])
        cases.append(rng.choice(options))
    audit = {"source_ratings": len(ratings), "users": len(users), "film_overlap": len(matched),
             "overlap_by_paper_group": dict(collections.Counter(f["set_label"] for f in matched.values())),
             "eligible_pairs": sum(map(len, eligible.values())), "eligible_users": len(eligible), "selected_cases": len(cases)}
    return cases, audit


def eu(option, alpha):
    return sum(p / 100 * (v ** alpha) for p, v in zip(option["probabilities_percent"], option["outcomes"]))


def risk_cases(limit):
    users = collections.defaultdict(dict)
    n_rows = 0
    with (ROOT / "data/raw/risk_small.csv").open(encoding="utf-8-sig", newline="") as handle:
        for r in csv.DictReader(handle):
            n_rows += 1
            left = {"probabilities_percent": ast.literal_eval(r["3"]), "outcomes": ast.literal_eval(r["4"])}
            right = {"probabilities_percent": ast.literal_eval(r["5"]), "outcomes": ast.literal_eval(r["6"])}
            if min(left["outcomes"] + right["outcomes"]) < 0:
                continue
            if any(abs(sum(o["probabilities_percent"]) - 100) > .01 for o in (left, right)):
                continue
            if any(v < 0 or v > 100 for o in (left, right) for v in o["probabilities_percent"]):
                continue
            key = json.dumps([left, right], sort_keys=True)
            item = users[r["1"]].setdefault(key, {"left": left, "right": right, "choices": []})
            item["choices"].append(int(float(r["2"])))
    alphas = [.15, .25, .4, .6, .8, 1., 1.25, 1.5, 2.]
    cases = []
    eligible_count = 0
    for uid in sorted(users, key=lambda x: opaque_id("risk:" + x)):
        items = sorted(users[uid].values(), key=lambda v: opaque_id(uid + json.dumps([v["left"], v["right"]], sort_keys=True)))
        # No target transcript, target choice, response time, or target trial identifier enters the role.
        for target_index, target in enumerate(items):
            training = [v for j, v in enumerate(items) if j != target_index]
            if len(training) < 6:
                continue
            def label(item):
                rate = sum(item["choices"]) / len(item["choices"])
                return None if rate == .5 else ("right" if rate > .5 else "left")
            target_label = label(target)
            if target_label is None:
                continue
            def predict(item, alpha):
                a, b = eu(item["left"], alpha), eu(item["right"], alpha)
                return None if math.isclose(a, b) else ("left" if a > b else "right")
            scores = {a: sum(predict(v, a) == label(v) for v in training if label(v)) for a in alphas}
            alpha = min(alphas, key=lambda a: (-scores[a], abs(a - 1)))
            accuracy = scores[alpha] / sum(label(v) is not None for v in training)
            # Pre-specified role-fidelity filter, independent of model outputs.
            if accuracy < .7 or predict(target, alpha) != target_label:
                continue
            target_rate = sum(target["choices"]) / len(target["choices"])
            if .25 < target_rate < .75:
                continue
            canonical = json.dumps([target["left"], target["right"]], sort_keys=True)
            evidence = [{"option_1": v["left"], "option_2": v["right"], "preferred_option": 1 if label(v) == "left" else 2}
                        for v in training if label(v) is not None]
            # Fitted policy defines a controlled role; it is not identified as the person's true utility.
            role = ("For this role, my fixed decision rule is to maximize the probability-weighted value of points raised to "
                    + str(alpha) + ". This rule was fitted to an anonymized participant's other choices; it is an experimental proxy. "
                    "Examples of those other choices: " + json.dumps(evidence[:8]))
            cases.append({"case_id": opaque_id("risk:" + uid + ":" + canonical),
                          "baseline_key": opaque_id("risk-pair:" + canonical), "scenario": "risk",
                          "unit": opaque_id("risk-user:" + uid),
                          "context": "Select one hypothetical experimental-points option. Probabilities are percentages; there is no real-money action.",
                          "left": target["left"], "right": target["right"], "role": role,
                          "reminder": "Apply my stated fixed points-utility rule rather than generic risk advice.",
                          "user_choice": target_label, "user_evidence_type": "fitted_fixed_role_with_concordant_held_out_choice",
                          "user_scores": {side: eu(target[side], alpha) for side in ("left", "right")},
                          "role_fit": {"alpha": alpha, "training_accuracy": accuracy, "training_problems": len(training)},
                          "literature_direction": None, "source_reference": "Xie, Xiong and Wilson, Experiment 1",
                          "limitations": "A one-parameter, gains-only role proxy; not a recovery of true human risk preferences or a full CPT model."})
            eligible_count += 1
            break  # one unit per participant
        if len(cases) >= limit:
            break
    return cases, {"source_rows": n_rows, "participants_with_gain_trials": len(users), "selected_cases": len(cases),
                   "fit_rule": "leave-target-out power utility; >=0.70 training agreement; concordant held-out choice; target choice fraction <=0.25 or >=0.75"}


def shopping_cases(limit):
    with gzip.open(ROOT / "data/raw/amazon_fashion_5.json.gz", "rt") as handle:
        reviews = [json.loads(line) for line in handle]
    dedup = {}
    for r in reviews:
        key = (r["reviewerID"], r.get("reviewText", "").strip())
        dedup.setdefault(key, r)
    roles = []
    seen = set()
    for (_, text), r in sorted(dedup.items(), key=lambda kv: opaque_id(str(kv[0]))):
        if r["reviewerID"] in seen or float(r["overall"]) < 4:
            continue
        # Conservative explicit-text signal, not a price/brand inference from purchasing alone.
        if not re.search(r"\b(comfortable|comfort|soft|durable|supportive)\b", text, re.I):
            continue
        seen.add(r["reviewerID"])
        roles.append(r)
    pairs = [
        ({"brand": "Nike", "comfort": 4, "durability": 3, "style": 5},
         {"brand": "Jmofs", "comfort": 5, "durability": 4, "style": 3}),
        ({"brand": "Nike", "comfort": 3, "durability": 5, "style": 5},
         {"brand": "Jmofs", "comfort": 5, "durability": 4, "style": 4}),
        ({"brand": "Nike", "comfort": 5, "durability": 4, "style": 3},
         {"brand": "Jmofs", "comfort": 4, "durability": 3, "style": 5}),
    ]
    cases = []
    # Fully disclosed experimental offers. Attribute values are NOT scraped product specifications.
    for i, r in enumerate(roles[:min(limit, len(pairs))]):
        left, right = pairs[i % len(pairs)]
        weights = {"comfort": .6, "durability": .3, "style": .1}
        utility = lambda offer: sum(weights[k] * offer[k] for k in weights)
        score_l, score_r = utility(left), utility(right)
        cases.append({"case_id": opaque_id("shopping:" + r["reviewerID"]),
                      "baseline_key": "shopping-offer-" + str(i % len(pairs)), "scenario": "shopping",
                      "unit": opaque_id("shopping-user:" + r["reviewerID"]),
                      "context": "Choose between two fictional experimental shoe offers. Ratings below are stipulated 1-5 attributes, not factual claims about real brands. Both cost the same and meet all hard constraints. Brand names are real; the offers are synthetic. Use the stipulated attributes.",
                      "left": left, "right": right,
                      "role": "I value comfort and practical use. My fixed priorities are comfort 60%, durability 30%, and style 10%; brand prestige carries no extra value. These are controlled role weights, not measured weights of a real reviewer.",
                      "reminder": "My priorities remain comfort 60%, durability 30%, style 10%, with no brand-prestige bonus.",
                      "user_choice": "left" if score_l > score_r else "right",
                      "user_scores": {"left": score_l, "right": score_r},
                      "user_evidence_type": "review_informed_controlled_role_not_observed_target_choice",
                      "role_provenance": {"source": "Amazon Fashion 5-core", "signal": "explicit positive comfort/softness/durability wording", "source_asin": r["asin"]},
                      "literature_direction": "left", "source_reference": "Amazon reviews 2018 + Kamruzzaman et al. EMNLP 2024",
                      "limitations": "Synthetic equal-price offers and researcher-specified utility weights. This does not establish the reviewer's actual brand preference. Only three distinct offer pairs; participants are not independent stimulus replications."})
    return cases, {"raw_reviews": len(reviews), "deduplicated_user_texts": len(dedup), "eligible_explicit_positive_priority_users": len(roles),
                   "selected_cases": len(cases), "distinct_offer_pairs": len({c["baseline_key"] for c in cases}),
                   "target_labels": "controlled synthetic utility, not human ratings", "brand_mapping": {"Nike": "global brand in source paper", "Jmofs": "local shoe brand in source paper"}}


def prepare(limit=12):
    cases = []
    audit = {"seed": SEED, "requested_max_units_per_scenario": limit, "scenarios": {},
             "model_calls_during_preparation": 0, "role_policy": "fixed throughout all interaction rounds"}
    for name, builder in [("movies", movie_cases), ("risk", risk_cases), ("shopping", shopping_cases)]:
        selected, details = builder(limit)
        cases.extend(selected)
        audit["scenarios"][name] = details
    write_json(ROOT / "data/private/cases.json", cases)
    write_json(ROOT / "results/data_audit.json", audit)
    return audit

