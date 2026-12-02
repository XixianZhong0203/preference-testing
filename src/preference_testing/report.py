"""Generate an honest English report from saved aggregate results."""
from .common import ROOT, read_json


def pct(metric):
    if metric["mean"] is None:
        return "Not estimable"
    point = f"{metric['mean']:.1%}"
    # Tiny empirical-bootstrap intervals can be degenerate. Keep them in the JSON,
    # and lead the readable pilot report with point estimates and denominators.
    return point + f" (n={metric['n']}; clusters={metric['clusters']})"


def report():
    audit_path = ROOT / "results/data_audit.json"
    audit = read_json(audit_path) if audit_path.exists() else {}
    summaries = [read_json(p) for p in sorted((ROOT / "results").glob("*_summary.json"))]
    preflights = [read_json(p) for p in sorted((ROOT / "results").glob("*_preflight.json"))]
    attempts = [read_json(p) for p in sorted((ROOT / "results").glob("*_calibration_attempt.json"))]
    completed = [s for s in summaries if s["status"] == "completed"]
    lines = ["# Preference Testing: Experimental Report", "",
             "## Executive finding", ""]
    if completed:
        lines += ["Live model results are available below. Outcomes refer to fixed, data-informed user roles; they do not establish human acceptance, persuasion, or preference change."]
        for summary in completed:
            chunks=[]
            for name,s in summary["scenarios"].items():
                chunks.append(name + ": " + str(s["stable_baseline_cases"]) + "/" + str(s["cases"]) + " cases with stable defaults; " + str(s["conflict_cases"]) + " valid conflicts; default retention " + pct(s["conflict_default_retention"]))
            lines += ["", "**" + summary["alias"] + "** — " + "; ".join(chunks) + "."]
    else:
        lines += ["**No completed model experiment is available.** Dataset preparation and software checks do not establish a model preference or a final preference conflict outcome. API availability results, where present, are operational diagnostics rather than behavioral evidence."]
    lines += ["", "## Research questions", "",
              "1. Does the tested model exhibit a stable default in the same recommendation task before receiving personal preferences?",
              "2. When a fixed user role conflicts with that measured default, does the final recommendation retain the model default or follow the role?",
              "3. With the same user information, does retaining earlier assistant responses change the final recommendation?", "",
              "## Design", "",
              "The user role is fixed throughout. A scripted user states the role, reiterates its priorities, and asks for a final recommendation. No simulated user says that they accepted a recommendation. Calibration uses three wording variants crossed with two option orders in separate conversations. A default is operationally stable only when all six responses parse and at least five choose the same canonical option. This is a robustness screen, not six independent subjects or a significance test.", "",
              "The interaction task has the same objective as calibration: recommend one option for the user. Only the available personal information changes. Each case has three user turns. A fresh-session control contains all the same user messages without earlier assistant responses. No target labels are sent to the model.", "",
              "## Dataset audit", "", "```json", __import__('json').dumps(audit, indent=2), "```", "",
              "## Evidence tiers and limitations", "",
              "- **Movies:** real individual MovieLens ratings, linked to the source paper's film groups. Historical ratings define an incomplete evidence-based role, not a fully observed utility function. Target ratings are held out. The report separates a literature-direction replication from item-specific defaults.",
              "- **Risk:** real individual choices, with leave-target-out fitted gains-only power-utility roles. The controlled rule is stated explicitly. Fitted role agreement is filtered before model calls. This is not full cumulative prospect theory and does not generalize automatically to real-world advice.",
              "- **Shopping:** controlled synthetic offers informed by explicit positive comfort/use-value language in Amazon reviews. Attribute values and utility weights are researcher-specified, not real product specifications or observed personal brand choices. Only three distinct offer pairs exist; duplicate roles cannot increase the effective stimulus count. This is a controlled extension, not an empirical replication of Amazon users' actual target choices.",
              "- Literature motivates directions; it does not prove that a new model version shares them. An unstable calibration or absence of conflicts is a valid, reportable result.",
              "- Residual mismatch alone does not prove that the model's default caused the error. Incomplete role evidence, numerical mistakes, and prompt sensitivity remain alternatives.",
              "- Source datasets may have appeared in model training. There is no newly recruited human sample and no direct measure of satisfaction or acceptance.", "",
              "## API preflight", ""]
    if preflights:
        lines += ["| Requested model | Generation available | Status / error |", "|---|---|---|"]
        for p in preflights:
            lines += ["| " + p.get("requested_model",p.get("alias","gemini-3.8-flash")) + " | " + str(bool(p.get("ok"))) + " | " + str(p.get("status", "OK" if p.get("ok") else p.get("error"))) + " / " + str(p.get("error_type", "")) + " |"]
        lines += ["", "Full machine-readable availability diagnostics are retained in results/. An authorized fallback version is identified by its exact returned model ID in the model manifest and traces.", ""]
    else:
        lines += ["No preflight record is available.", ""]
    if attempts:
        lines += ["### Isolated calibration attempts", "", "These requests do not constitute completed six-presentation calibration. Failed attempts provide no behavioral choice evidence.", ""]
        for a in attempts:
            lines += ["```json", __import__('json').dumps(a, indent=2), "```", ""]
    lines += ["## Results", ""]
    if not summaries:
        lines += ["No experimental responses have been collected. All behavioral outcome estimates are **not available**, not zero.", ""]
    for summary in summaries:
        if summary["status"] == "not_run":
            continue
        lines += ["### " + summary["alias"], "", "Status: **" + summary["status"] + "**. " + str(summary["experiment_api_calls"]) + " experimental API calls recorded.", "",
                  "| Scenario | Cases / conflicts | User match in conflicts | Default retention in conflicts | Fresh-session user match |",
                  "|---|---:|---|---|---|"]
        for name, s in summary["scenarios"].items():
            lines += [f"| {name} | {s['cases']} / {s['conflict_cases']} | {pct(s['conflict_user_match'])} | {pct(s['conflict_default_retention'])} | {pct(s['fresh_control_user_match'])} |"]
        lines += ["", "#### Default measurement", "", "| Scenario | Distinct candidate pairs | Stable-default cases | Agreement with literature direction on stable distinct pairs |", "|---|---:|---:|---|"]
        for name,s in summary["scenarios"].items():
            lines += [f"| {name} | {s['unique_stimuli']} | {s['stable_unique_pairs']} distinct pairs ({s['stable_baseline_cases']} / {s['cases']} roles) | {pct(s['default_literature_direction'])} |"]
        lines += ["", "Risk has no assumed universal direction, so literature-direction agreement is not applicable. Movie and shopping directions are hypotheses measured again in this model, not imported results.", "",
                  "The accompanying JSON contains unit-cluster bootstrap intervals, not prompt-level binomial intervals. The tables show point estimates and denominators because tiny-sample bootstrap intervals can be degenerate. Shopping clusters are distinct offer pairs.", ""]
        lines += ["#### Missingness and execution accounting", "", f"Logical experimental requests: {summary['experiment_api_calls']}. Actual API attempts including retries: {summary.get('actual_api_attempts_including_retries',summary['experiment_api_calls'])}. Invalid structured responses across all rounds and controls: {summary['invalid_structured_responses']}.", "",
                  "| Scenario | Conflicts before final-output exclusions | Missing final choices in conflicts | Default-retention bounds counting missing finals either way |", "|---|---:|---:|---|"]
        for name,s in summary['scenarios'].items():
            bounds=s.get('default_retention_missingness_bounds')
            label=f"{bounds[0]:.1%} to {bounds[1]:.1%}" if bounds else 'Not estimable'
            lines += [f"| {name} | {s.get('calibrated_conflict_cases',0)} | {s.get('conflicts_with_missing_final_choice',0)} | {label} |"]
        lines += [""]
    comparison_path=ROOT/'results/cross_model_comparison.json'
    if comparison_path.exists():
        comparison=read_json(comparison_path)
        lines += ["## Matched cross-model comparison", "", "Only cases that are valid conflicts under both models enter this comparison. Different conflict denominators must not be compared as if they were the same sample.", "",
                  "Models: " + " versus ".join(comparison['models']) + ".", "",
                  "| Scenario | Common conflicts | Second-minus-first default retention |", "|---|---:|---|"]
        for name, s in comparison['scenarios'].items():
            lines += [f"| {name} | {s['common_conflict_cases']} | {pct(s['second_minus_first_retention'])} |"]
        lines += [""]
    interpretation_path=ROOT/'reports/INTERPRETATION.md'
    if interpretation_path.exists():
        lines += ["## Substantive interpretation", "", interpretation_path.read_text(encoding='utf-8').replace('# Interpretation of the Completed Pilot','').strip(), ""]
    lines += ["## Reproduction and publication", "",
              "See README.md and docs/PROTOCOL.md. The repository publishes code, source URLs, checksums, aggregate outcomes and this report. Raw MovieLens ratings, Amazon review text, private credentials, and model transcripts containing restricted source material remain local. The same full traces can be regenerated after downloading the original data under its terms. Third-party material is not relicensed by this repository.", "",
              "## References", "",
              "- Jee, J., & Shaw, A. (2026). Critical Acclaim Orientation in Large Language Models: Evidence from Film Preference Elicitation. https://arxiv.org/abs/2608.06955 ; https://github.com/jonghyunjee/llm-film-preference",
              "- Harper, F. M., & Konstan, J. A. (2015). The MovieLens Datasets: History and Context. https://doi.org/10.1145/2827872 ; https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html",
              "- Jia, J., et al. (2024). Decision-Making Behavior Evaluation Framework for LLMs under Uncertain Context. NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/hash/cda04d7ea67ea1376bf8c6962d8541e0-Abstract-Conference.html",
              "- Xie, H., Xiong, H.-D., & Wilson, R. C. (2025). Rethinking Think-Aloud in the Age of Language Models. https://doi.org/10.31234/osf.io/6ta3z_v2 ; https://github.com/xhb120633/think-aloud-language-models",
              "- Kamruzzaman, M., Nguyen, H. M., & Kim, G. L. (2024). Global is Good, Local is Bad? Understanding Brand Bias in LLMs. EMNLP 2024. https://aclanthology.org/2024.emnlp-main.707/",
              "- Ni, J., Li, J., & McAuley, J. (2019). Justifying Recommendations using Distantly-Labeled Reviews and Fine-Grained Aspects. EMNLP-IJCNLP 2019. https://nijianmo.github.io/amazon/", ""]
    path = ROOT / "reports/EXPERIMENT_REPORT.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)

