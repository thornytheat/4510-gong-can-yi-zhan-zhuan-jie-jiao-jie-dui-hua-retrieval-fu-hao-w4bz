from ..textscan import tokens
from .contracts import Candidate, Retrieval
from .matching import channel_counters, fuse, lexical, matched_ratio, quorum


def domain_lanes(valid, demand, text):
    matched = {'desk-procedure': {}, 'phrase-lines': {}}
    desk = demand.facets.get('desk')
    duty = demand.facets.get('duty')
    for key, row in valid.items():
        attrs = row['attrs']
        if desk == attrs['desk'] or duty == attrs['duty']:
            matched['desk-procedure'][key] = 1 + (desk == attrs['desk']) + (duty == attrs['duty'])
        hits = matched_ratio(attrs['steps'], demand.terms)
        if hits:
            matched['phrase-lines'][key] = hits
    return matched


def shortlist(snapshot, inventory, request, settings):
    if not inventory:
        return Retrieval((), {}, 'NO_ELIGIBLE_ENTRY')
    baseline, matched = lexical(request.terms, snapshot['postings'], inventory)
    channels = quorum({'register': baseline, **corroborate(request, inventory, domain_lanes(inventory, request, baseline))}, request, baseline)
    weights = {'register': 1.0, **settings['channels']}
    ranking = fuse(channels, constant=settings.get('rank_constant', 14), channel_weight=weights)
    top = ranking[:settings.get('recall_budget', 90)]
    output = tuple(Candidate(key, reasons, matched.get(key, ()), score, inventory[key]) for key, score, reasons in top)
    check = channel_counters(channels, output)
    return Retrieval(output, check, 'RECALLED' if output else 'NO_MATCHING_TERM')

def corroborate(request, board, proposed):
    primary_route = proposed.get('desk-procedure', {})
    compatible_route = proposed.get('phrase-lines', {})
    label = request.facets.get('desk')
    method = request.facets.get('delivery_mode')
    if label is None and method is None:
        return proposed
    evidence = batch_evidence(request, board, primary_route, compatible_route)
    selected = {}
    for lane, scores in proposed.items():
        adjusted = {}
        for identifier, point in scores.items():
            datum = evidence[identifier]
            penalty = datum['conflicting'] * 0.30
            excess = datum['alignment'] * 0.18
            if point > 0:
                adjusted[identifier] = point * (1.0 + excess - penalty)
        selected[lane] = adjusted
    return selected


def batch_evidence(request, approved, primary, compatibility):
    ideal = request.facets.get('desk')
    variant = request.facets.get('delivery_mode')
    wanted = set(request.terms)
    evaluated = {}
    for key, offer in approved.items():
        profile = offer['attrs']
        common = len(wanted.intersection(tokens(profile['duty'])))
        expected = ideal is not None and profile['desk'] != ideal
        selector = variant is not None and variant not in profile['transfers']
        agreement = ((key in primary) + (key in compatibility)) / 2
        room = max(0, profile['plan_minutes']) / (1 + max(0, profile['plan_minutes']) + profile['lead_minutes'])
        evaluated[key] = dict(alignment=agreement + min(common, 4) / 4 + room / 4,
                              conflicting=expected + selector)
    return evaluated
