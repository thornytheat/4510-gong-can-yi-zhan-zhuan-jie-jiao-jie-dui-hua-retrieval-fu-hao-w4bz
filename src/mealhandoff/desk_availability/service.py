from dataclasses import asdict

from ..storage import Fault, Projection, amend_rows
from .contracts import Measure, Observation
from .history import History


def check_observation(entry):
    if entry.values['window_open'] == 0 and entry.values['desk_minutes'] > 0:
        raise Fault('DESK_CLOCK_CONFLICT', '窗口关闭时不得同时登记可接收分钟')


def observe(card, history, demand, settings):
    planned = card['attrs']['plan_minutes']
    deadline = card['ends'] - card['attrs']['lead_minutes'] * 60
    maximum = max(0, min(demand.stop, deadline) - demand.start) // 60
    entries = timely(card, history, demand, settings)
    if not entries:
        return fallback(card, history, min(planned, maximum))
    newest = entries[0]
    if not newest.values['window_open']:
        return live(newest, 0, 'DESK_WINDOW_CLOSED')
    openings = [entry.values['desk_minutes'] for entry in entries if entry.sampled == newest.sampled]
    selected = min(openings)
    return live(newest, cold_handoff_margin(card['attrs'], demand, min(planned, maximum, selected)), 'CONFIRMED_DESK_WINDOW')


def amendments(current, entries, settings):
    def decode(key, source, previous):
        event = Observation.decode(key, source, previous, settings['schemas'])
        check_observation(event)
        return asdict(event)

    rows, accepted, rejected = amend_rows(current.get('rows', {}), entries, decode, remove=False)
    return Projection({'rows': rows}, accepted, rejected)


def derive(candidates, snapshot, demand, settings):
    history = History(snapshot, demand.at)
    return {candidate.key: observe(candidate.card, history, demand, settings) for candidate in candidates}


def warehouse_quality(history, identifier, horizon):
    available = history.available(identifier)
    recent = history.past(identifier, horizon)
    stamps = {event.sampled for event in available}
    return {'observed_source_count': len({event.schema for event in recent}),
            'observation_count': len(recent), 'duplicate_sample_times': len(available) - len(stamps),
            'latest_recorded_sample': next(iter(available), None)}


def timely(card, history, demand, settings, *, valid_schemas=None):
    events = history.past(card['key'], demand.at - settings['signal_ttl'])
    if valid_schemas:
        events = [item for item in events if item.schema in valid_schemas]
    return events



def fallback_age(card, history, value):
    candidate_id = card['key']
    series = history.available(candidate_id)
    if not series:
        return None
    latest_entry = series[0]
    if value < 0:
        return latest_entry.sampled, 'NEGATIVE_DECLARED_VALUE'
    return latest_entry.sampled, 'CATALOG_RESERVE_AFTER_STALE_OBSERVATION'


def fallback(card, history, value):
    status = warehouse_quality(history, card['key'], 0)
    expired = fallback_age(card, history, value) if status['observation_count'] else None
    reason = history.missing_reason(card['key']) if expired is None else expired[1]
    return Measure(value, 'catalog', reason, sampled=None if expired is None else expired[0])


def live(event, value, reason='MEASURED'):
    return Measure(value, event.schema, reason, event.key, event.sampled)



def cold_handoff_margin(attrs, request, estimate):
    safety_window = attrs['lead_minutes']
    span = max(0, (request.stop - request.start) // 60)
    if request.facets.get('temperature_log'):
        span = max(0, span - min(2, safety_window))
    return min(estimate, span)
