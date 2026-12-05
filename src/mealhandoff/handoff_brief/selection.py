import re
from ..textscan import tokens as step_words
from collections import Counter

from .contracts import Decision, Offer


def steps(text):
    for item in re.finditer(r'[^\n]+', text):
        value = item.group()
        yield value, [item.start(), item.end()]


def allocate(prospects, demand, measures, settings, reader):
    choices, reasons = [], Counter()
    for memo in prospects:
        card = memo.card
        attrs = card['attrs']
        reading = measures[memo.key]
        window = min(demand.stop, card['ends'] - attrs['lead_minutes'] * 60)
        if reading.value <= 0 or window <= demand.start:
            reasons['DESK_NOT_ACCEPTING'] += 1
            continue
        requested = set(demand.terms)
        lines = [(len(requested.intersection(step_words(line))), line, offsets) for line, offsets in steps(card['content'])]
        matched = sorted((row for row in lines if row[0]), key=lambda item: (-item[0], item[2][0]))
        if not matched:
            reasons['NO_HIGHLIGHTABLE_STEP'] += 1
            continue
        for count, body, offsets in matched[:2]:
            value = count / max(1, len(requested)) + memo.strength
            choices.append(Offer(memo, value, 'ON_DUTY_CITATION', {'memo': attrs['memo'], 'edition': attrs['edition'],
                                 'section': attrs['section'], 'desk': attrs['desk'], 'duty': attrs['duty'],
                                 'cutoff': window, 'quote': body, 'span': offsets}))
    choices.sort(key=lambda item: (-item.value, item.detail['section'], item.detail['span']))
    final = consolidate(choices, demand, settings['max_quotes_per_desk'])
    return final, reasons, 'HANDOFF_EVIDENCE' if final else 'INSUFFICIENT_EVIDENCE'


def consolidate(chapters, request, role_limit):
    results = []
    marks = set()
    by_site = Counter()
    for option in chapters:
        evidence = option.detail
        site = evidence['desk']
        if by_site[site] == role_limit or evidence['cutoff'] <= request.start:
            continue
        identity = (evidence['quote'], site)
        if identity not in marks:
            results.append(option)
            marks.add(identity)
            by_site[site] += 1
    return results


def coverage_table(citations, request):
    coverage = {}
    for record in citations:
        scope = record['desk']
        block = coverage.setdefault(scope, {'sources': set(), 'until': record['cutoff'], 'duties': set()})
        block['sources'].add(record['memo'])
        block['until'] = min(block['until'], record['cutoff'])
        block['duties'].add(record['duty'])
    return {key: {'sources': sorted(group['sources']), 'seconds_remaining': max(0, group['until'] - request.start),
                  'duties': sorted(group['duties'])} for key, group in coverage.items()}


def batch_check(desk, offer):
    first, after = offer.detail['span']
    source = offer.candidate.card['content']
    scoped = {'station': desk['desk'], 'memo_edition': desk['edition'], 'contact_window': offer.detail['cutoff'],
              'accepted_modes': desk['transfers'], 'approval_required': bool(desk['accepts_temp_log'])}
    if source[first:after] != offer.detail['quote'] or after <= first:
        return 'HANDOFF_SPAN_CHANGED', scoped
    return None, scoped


def contract_check(options):
    bounds = {}
    for option in options:
        key = option.detail['desk'], option.detail['memo'], option.detail['section']
        known = bounds.setdefault(key, set())
        current = tuple(option.detail['span'])
        if current in known:
            return 'DUPLICATE_MEMO_SPAN'
        known.add(current)
    return None
