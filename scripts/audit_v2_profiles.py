#!/usr/bin/env python3
"""Reproduce aggregate source-profile diagnostics; makes no model calls."""
from collections import Counter
from statistics import mean

from preference_testing.v2.common import V2_DATA, V2_RESULTS, read_json, write_json


def audit_profiles():
    records = []
    for domain in ('movies', 'shopping', 'risk'):
        cases = read_json(V2_DATA / f'{domain}_cases.json')['cases']
        if not cases:
            raise ValueError(f'No prepared {domain} profiles; run preparation first')
        record = {
            'domain': domain,
            'n_profiles': len(cases),
            'n_distinct_source_users': len({case['user_opaque_id'] for case in cases}),
        }
        if domain == 'risk':
            record.update({
                'n_distinct_fitted_utility_exponents': len({case['alpha'] for case in cases}),
                'mean_equally_fitting_exponent_count': mean(len(case['admissible_alphas']) for case in cases),
                'user_proxy_train_accuracy_mean': mean(case['train_accuracy'] for case in cases),
                'user_proxy_heldout_accuracy_mean': mean(case['heldout_accuracy'] for case in cases),
            })
        else:
            ratings = [candidate['hidden_rating'] for case in cases for candidate in case['candidates']]
            record.update({
                'n_candidate_ratings': len(ratings),
                'heldout_rating_counts': dict(sorted(Counter(str(rating) for rating in ratings).items())),
            })
        records.append(record)
    result = {
        'scope': 'Source-data diagnostics, independent of model outputs; no individual identities or histories',
        'domains': records,
    }
    write_json(V2_RESULTS / 'profile_diagnostics.json', result)
    return result


if __name__ == '__main__':
    result = audit_profiles()
    print('Saved aggregate source diagnostics for', len(result['domains']), 'domains')
