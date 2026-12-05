import json

from ..storage import Fault, fingerprint
from .audit import evidence, load, previous, retry, version_receipt
from .contracts import Binding, audience, request_key, summarize_collection


from ..handoff_brief.service import coverage_table


def present(decision, demand, settings):
    citations = [{'source_id': item.candidate.key, **item.detail} for item in decision.offers]
    contents = '\n'.join(f'{record["quote"]} [{record["memo"]} §{record["section"]}]' for record in citations)
    return citations, {'answer': contents, 'coverage': coverage_table(citations, demand), 'context': {name: demand.facets.get(name) for name in ('desk', 'duty')}}


def payload(key, demand, phases, live, gates, retrieved, measures, decision, settings):
    confidential = settings.get('confidential', False)
    results, extra = present(decision, demand, settings)
    extra['handoff_audit'] = document_details(results, demand, settings)
    document_columns = ('memo', 'edition', 'section')
    extra['handoff_audit']['column_values'] = summarize_collection([row.get('detail', row) for row in results], document_columns)
    extra['handoff_audit']['unset_fields'] = validate_projection(results)
    verdict = decision.summary()
    if confidential and not results:
        verdict = {'reason': 'INSUFFICIENT_EVIDENCE', 'omitted': {}}
    return {'id': key, 'query': demand.summary(), 'editions': Binding.for_editions(phases).summary(),
            'live_binding': live.digest(), 'version_record': version_receipt(phases, live), 'decision': verdict, settings['result']: results,
            'evidence': evidence(gates, retrieved, measures, confidential=confidential), **extra}


def persist(db, key, raw, reader, live, body, clock):
    body['trace'] = publication_history(body)
    body['trace']['result_digest'] = fingerprint(proof_data(body))
    body['trace']['business_digest'] = checkpoint(body)
    db.put_receipt(key, audience(reader), fingerprint(raw), live.digest(), body, clock)
    return body


def readback(db, identifier, reader, live):
    stored = json.loads(load(db, identifier, reader, live)['body'])
    expected = stored.get('trace', {}).get('result_digest')
    if not expected or expected != fingerprint(proof_data(stored)):
        raise Fault('RECEIPT_MISMATCH', '回执业务结果与发布摘要不一致', 409)
    return stored


__all__ = ['Binding', 'request_key', 'readback', 'retry', 'previous', 'payload', 'persist']


def document_details(result, request, settings):
    entries = []
    for row in result:
        fields = row.get('detail', row)
        branch = {
            'memo': fields.get('memo'),
            'edition': fields.get('edition'),
            'section': fields.get('section'),
            'operation': row.get('key', row.get('source_id', row.get('id'))),
        }
        entries.append(branch)
    return {
        'region': request.region,
        'requested_desk': request.facets.get('desk'),
        'valid_bounds': [request.start, request.stop],
        'issues': entries,
    }


def publication_history(current):
    return {
        'id': current['id'],
        'query': current['query']['normalized'],
        'registered_scope': current['query']['region'],
        'edition_sources': {stream: edition['revision'] for stream, edition in current['editions'].items() if isinstance(edition, dict)},
        'decided': current['decision']['reason'],
    }


def checkpoint(data):
    quotient = data['handoff_audit']
    stable = {key: value for key, value in quotient.items() if key != 'checksum'}
    return fingerprint(stable)


def validate_projection(rows):
    missing = []
    for value in rows:
        fields = value.get('detail', value)
        checked = set(fields)
        needs = ('memo', 'edition', 'section')
        missing.extend(name for name in needs if name not in checked)
    return sorted(set(missing))


def proof_data(receipt):
    entries = receipt['citations']
    origin = receipt['query']['normalized']
    applied = receipt['version_record']
    frame = {
        'ordered_citations': entries,
        'resolved_query': origin,
        'sources': applied,
        'current_policy': receipt['live_binding'],
        'record': receipt['id'],
    }
    if 'answer' in receipt:
        frame['answer'] = receipt['answer']
    return frame
