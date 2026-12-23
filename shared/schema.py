"""Checks a value against a JSON Schema, with the standard library alone.

It knows the part of JSON Schema (2020-12) that the schemas in shared/ use. A rule it does not know is an error, never skipped, so a
schema cannot promise more than is checked. Other tools can read the same schemas."""
import json, re

TYPES = dict(object=lambda v: type(v) is dict, array=lambda v: type(v) is list, string=lambda v: type(v) is str, boolean=lambda v: type(v) is bool,
             integer=lambda v: type(v) is int, number=lambda v: type(v) in (int, float), null=lambda v: v is None)
NOTES = {'$schema', '$id', '$defs', 'title', 'description'}
RULES = {'$ref', 'type', 'const', 'enum', 'oneOf', 'properties', 'required', 'additionalProperties', 'items', 'minItems', 'maxItems', 'minLength', 'maxLength', 'pattern', 'minimum', 'maximum', 'exclusiveMinimum'}


def strict(text):
    """JSON without double names, NaN or half characters, which readers understand differently."""
    def once(pairs):
        if len(dict(pairs)) != len(pairs): raise ValueError('the same name twice')
        return dict(pairs)

    def never(name): raise ValueError(name + ' is not JSON')
    value = json.loads(text, object_pairs_hook=once, parse_constant=never)
    json.dumps(value, ensure_ascii=False).encode('utf-8')
    return value


def errors(value, rule, root=None, at='$'):
    """What is wrong, as sentences; [] if nothing. Values are never repeated in them, because they may be private."""
    root = root or rule
    unknown = set(rule) - RULES - NOTES
    if unknown: raise ValueError('%s: this checker does not know %s' % (at, ', '.join(sorted(unknown))))
    out = []
    if '$ref' in rule: out += errors(value, root['$defs'][rule['$ref'].rpartition('/')[2]], root, at)
    kinds = rule.get('type', [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    if kinds and not any(TYPES[k](value) for k in kinds): return out + ['%s is not %s' % (at, ' or '.join(kinds))]
    same = lambda a: type(a) is type(value) and a == value
    if 'const' in rule and not same(rule['const']): out.append('%s is not %s' % (at, json.dumps(rule['const'])))
    if 'enum' in rule and not any(map(same, rule['enum'])): out.append('%s is none of the known words' % at)
    if 'oneOf' in rule and sum(not errors(value, r, root, at) for r in rule['oneOf']) != 1: out.append('%s fits none or several of its forms' % at)
    if type(value) is dict:
        known = rule.get('properties', {})
        out += ['%s.%s is missing' % (at, k) for k in rule.get('required', []) if k not in value]
        if rule.get('additionalProperties') is False and set(value) - set(known): out.append('%s has %d unknown fields' % (at, len(set(value) - set(known))))
        for k in known.keys() & value.keys(): out += errors(value[k], known[k], root, '%s.%s' % (at, k))
    if type(value) is list:
        if not rule.get('minItems', 0) <= len(value) <= rule.get('maxItems', len(value)): out.append(at + ' has too few or too many entries')
        if 'items' in rule: out += [e for n, v in enumerate(value) for e in errors(v, rule['items'], root, '%s[%d]' % (at, n))]
    if type(value) is str:
        if not rule.get('minLength', 0) <= len(value) <= rule.get('maxLength', len(value)): out.append(at + ' is too short or too long')
        if 'pattern' in rule and not re.search(rule['pattern'], value): out.append(at + ' has the wrong form')
    if type(value) in (int, float):
        if value < rule.get('minimum', value) or value > rule.get('maximum', value) or 'exclusiveMinimum' in rule and value <= rule['exclusiveMinimum']: out.append(at + ' is out of range')
    return out
