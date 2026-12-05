from ..storage import Projection, amend_rows, fingerprint
from .eligibility import AccessMatrix, GateResult, encode


def domain_limit(rule, card, demand):
    requested = demand.facets
    if requested.get('desk') and rule['desk'] not in (requested['desk'], 'all'):
        return 'OTHER_DESK'
    if requested.get('duty') and rule['duty'] not in (requested['duty'], 'both'):
        return 'OTHER_DUTY'
    if demand.start >= card['ends'] - rule['lead_minutes'] * 60:
        return 'HANDOFF_CUTOFF'
    return specialist_review(rule, card, demand)


def specialist_review(record, memo, demand):
    boundary = demand.facets
    service = boundary.get('delivery_mode')
    if service and service not in record['transfers']:
        return 'HANDOFF_MODE'
    if boundary.get('temperature_log') and not record['accepts_temp_log']:
        return 'TEMPERATURE_RECEIPT_UNAVAILABLE'
    scheme = boundary.get('form_language')
    if scheme and scheme not in record['form_languages']:
        return 'FORM_LANGUAGE'
    return None


def amendments(active, change_set):
    live_book = active.get('rows', {})
    mapped, allowed, issues = amend_rows(live_book, change_set, encode)
    return Projection(dict(rows=mapped), allowed, issues)


def live_window(rows, policy, reader, clock):
    matrix = AccessMatrix(policy.get('rows', {}), reader, clock)
    return fingerprint(matrix.stamp(rows))


def reason_for(card, matrix, request, confidential):
    present = matrix.as_of
    if scoped := matrix.visible_now(card):
        return scoped
    if confidential and not card['starts'] <= present < card['ends']:
        return 'DOCUMENT_EXPIRED'
    if card['starts'] >= request.stop or card['ends'] <= request.start:
        return 'OUTSIDE_WINDOW'
    if request.region and request.region != card['region']:
        return 'REGION'
    if embargo := matrix.blocked(card, request.start, request.stop):
        return embargo
    return domain_limit(card['attrs'], card, request)


def restrict(rows, register, demand, reader, clock, *, confidential=False):
    matrix = AccessMatrix(register.get('rows', {}), reader, clock)
    excluded, visible = {}, {}
    for key, document in rows.items():
        problem = reason_for(document, matrix, demand, confidential)
        if not problem:
            visible[key] = document
            continue
        excluded[key] = problem
    return GateResult(visible, excluded, restriction_summary(demand, excluded))


def restriction_summary(request, verdict):
    facets = ('delivery_mode', 'temperature_log', 'form_language',)
    active = {item: request.facets[item] for item in facets if item in request.facets}
    return {'additional_filters': active,
            'evaluated': sum(1 for reason in verdict.values() if reason not in ('AUDIENCE','SCOPE'))}
