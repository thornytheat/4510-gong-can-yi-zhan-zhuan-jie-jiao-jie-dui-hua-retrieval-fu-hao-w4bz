from dataclasses import asdict, dataclass

from ..storage import Fault, integer, record, sequence, string
from ..textscan import normalize


@dataclass(frozen=True, slots=True)
class Card:
    key: str
    title: str
    content: str
    aliases: tuple[str, ...]
    region: str
    family: str
    source: str
    starts: int
    ends: int
    roles: tuple[str, ...]
    attrs: dict

    @classmethod
    def decode(cls, key, raw, fields):
        start = integer(raw.get('starts'), 'starts')
        end = integer(raw.get('ends'), 'ends')
        if start >= end:
            raise Fault('EMPTY_WINDOW', '目录条目须有独立的开始与结束时刻')
        aliases = sequence(raw.get('aliases', []), 'aliases', 26)
        roles = sequence(raw.get('roles', ['public']), 'roles', 12)
        if not roles:
            raise Fault('EMPTY_AUDIENCE', '条目须明确声明公开或允许的身份')
        return cls(key, string(raw.get('title'), 'title', 145),
                   string(raw.get('content'), 'content', 6400),
                   tuple(dict.fromkeys(string(alias, 'alias', 85) for alias in aliases)),
                   normalize(string(raw.get('region'), 'region', 65)),
                   normalize(string(raw.get('family'), 'family', 65)),
                   normalize(string(raw.get('source'), 'source', 65)), start, end,
                   tuple(sorted({normalize(string(role, 'role', 40)) for role in roles})),
                   HandoffMemo.from_wire(raw.get('attrs'), fields).to_wire())

    def as_entry(self):
        result = asdict(self)
        result['aliases'] = list(result['aliases'])
        result['roles'] = list(result['roles'])
        return result


@dataclass(frozen=True, slots=True)
class HandoffMemo:
    memo: str
    edition: int
    section: int
    desk: str
    duty: str
    scope: str | None
    lead_minutes: int
    plan_minutes: int
    steps: tuple[str, ...]
    transfers: tuple[str, ...]
    accepts_temp_log: int
    form_languages: tuple[str, ...]

    @classmethod
    def from_wire(cls, row, spec):
        fields = record(row)
        unknown = fields.keys() - spec.keys()
        if unknown:
            raise Fault('UNKNOWN_ATTRIBUTE', '含有该业务登记册未声明的字段：' + ', '.join(sorted(unknown)))
        return cls(
            memo=normalize(string(fields.get('memo'), 'memo', 92)),
            edition=integer(fields.get('edition'), 'edition', spec['edition']['min'], spec['edition']['max']),
            section=integer(fields.get('section'), 'section', spec['section']['min'], spec['section']['max']),
            desk=normalize(string(fields.get('desk'), 'desk', 92)),
            duty=normalize(string(fields.get('duty'), 'duty', 92)),
            scope=optional_text(fields.get('scope'), 'scope'),
            lead_minutes=integer(fields.get('lead_minutes'), 'lead_minutes', spec['lead_minutes']['min'], spec['lead_minutes']['max']),
            plan_minutes=integer(fields.get('plan_minutes'), 'plan_minutes', spec['plan_minutes']['min'], spec['plan_minutes']['max']),
            steps=normalized_set(fields.get('steps'), 'steps'),
            transfers=normalized_set(fields.get('transfers'), 'transfers'),
            accepts_temp_log=integer(fields.get('accepts_temp_log'), 'accepts_temp_log', spec['accepts_temp_log']['min'], spec['accepts_temp_log']['max']),
            form_languages=normalized_set(fields.get('form_languages'), 'form_languages'),
        )

    def to_wire(self):
        return {
            'memo': self.memo,
            'edition': self.edition,
            'section': self.section,
            'desk': self.desk,
            'duty': self.duty,
            'scope': self.scope,
            'lead_minutes': self.lead_minutes,
            'plan_minutes': self.plan_minutes,
            'steps': list(self.steps),
            'transfers': list(self.transfers),
            'accepts_temp_log': self.accepts_temp_log,
            'form_languages': list(self.form_languages),
        }


def normalized_set(values, label):
    allowed = {normalize(string(item, label, 85)) for item in sequence(values, label, 16)}
    return tuple(sorted(allowed))


def optional_text(item, label):
    return normalize(string(item, label, 92)) if item is not None else None
