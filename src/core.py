import html as htmllib
import re

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

MAX_OUTLINE = 20000
MAX_QUESTIONS = 100
MAX_LINE = 2000
MAX_LABEL = 300
MAX_OPTIONS = 50
MAX_OPTION_LEN = 100

TYPES = {'text', 'longtext', 'email', 'number', 'date', 'url', 'choice', 'multichoice', 'dropdown', 'yesno', 'rating'}
ALIASES = {
    'string': 'text', 'paragraph': 'longtext', 'textarea': 'longtext', 'comment': 'longtext',
    'integer': 'number', 'single': 'choice', 'radio': 'choice', 'multiple': 'multichoice',
    'checkbox': 'multichoice', 'checkboxes': 'multichoice', 'select': 'dropdown',
    'boolean': 'yesno', 'yes/no': 'yesno',
}
CHOICE_TYPES = {'choice', 'multichoice', 'dropdown'}
ENUM_TYPES = CHOICE_TYPES | {'yesno'}
SURVEY_TYPES = {
    'text': 'text', 'email': 'text', 'number': 'text', 'date': 'text', 'url': 'text',
    'longtext': 'comment', 'choice': 'radiogroup', 'yesno': 'radiogroup',
    'multichoice': 'checkbox', 'dropdown': 'dropdown', 'rating': 'rating',
}

BULLET_RE = re.compile(r'^\s*(?:[-*]|\d+[.)])\s+')
LINE_RE = re.compile(r'^(.*?)\s*\(([^()]*)\)\s*$')
IF_RE = re.compile(r'^if\s+q(\d+)\s*(!=|=)\s*(.+)$', re.I)
RATING_RE = re.compile(r'^rating(?:\s+1\s*-\s*(\d+))?$')

SCRIPT = (
    "<script>(function(){var f=document.getElementById('generated-form');"
    "function upd(){var d=new FormData(f);f.querySelectorAll('[data-if-q]').forEach(function(el){"
    "var m=d.getAll(el.getAttribute('data-if-q')).indexOf(el.getAttribute('data-if-val'))>=0;"
    "el.hidden=el.getAttribute('data-if-op')==='='?!m:m;"
    "el.querySelectorAll('input,select,textarea').forEach(function(i){i.disabled=el.hidden;});});}"
    "f.addEventListener('input',upd);f.addEventListener('change',upd);upd();})();</script>"
)


def _text(data, key, default, max_len, required=False):
    value = data.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise ValueError('"%s" must be a string' % key)
    value = value.strip()
    if required and not value:
        raise ValueError('"%s" must be a non-empty string' % key)
    if len(value) > max_len:
        raise ValueError('"%s" is longer than %d characters' % (key, max_len))
    return value


def _resolve_if(token, where, questions):
    m = IF_RE.match(token)
    n = int(m.group(1))
    op = m.group(2)
    value = m.group(3).strip().strip(chr(39) + chr(34))
    if n < 1 or n > len(questions):
        raise ValueError(where + 'condition refers to q%d, but it must be an earlier question (%d question(s) so far)' % (n, len(questions)))
    target = questions[n - 1]
    if target['type'] in ENUM_TYPES:
        match = [o for o in target['options'] if o.casefold() == value.casefold()]
        if not match:
            raise ValueError(where + 'condition value "%s" is not one of the options of q%d: %s' % (value, n, ' | '.join(target['options'])))
        value = match[0]
    if not value:
        raise ValueError(where + 'condition value is empty')
    return {'question': target['id'], 'operator': op, 'value': value}


def _parse_line(raw, lineno, questions):
    where = 'Line %d: ' % lineno
    if len(raw) > MAX_LINE:
        raise ValueError(where + 'line is longer than %d characters' % MAX_LINE)
    line = BULLET_RE.sub('', raw).strip()
    m = LINE_RE.match(line)
    if m:
        label, spec = m.group(1).strip(), m.group(2)
    else:
        label, spec = line, ''
    if not label:
        raise ValueError(where + 'question text is empty')
    if len(label) > MAX_LABEL:
        raise ValueError(where + 'question text is longer than %d characters' % MAX_LABEL)
    qtype, required, options, rating_max = 'text', False, [], None
    type_token, if_token = None, None
    for part in [p.strip() for p in spec.split(',')]:
        if not part:
            continue
        low = part.lower()
        if low == 'required':
            required = True
        elif low == 'optional':
            required = False
        elif IF_RE.match(part):
            if if_token is not None:
                raise ValueError(where + 'only one "if" condition is allowed per question')
            if_token = part
        else:
            if type_token is not None:
                raise ValueError(where + 'more than one question type given ("%s"); separate answer options with | and not commas' % part)
            type_token = part
    if type_token is not None:
        name, sep, opt_text = type_token.partition(':')
        name = name.strip().lower()
        rm = RATING_RE.match(name)
        if rm:
            qtype = 'rating'
            rating_max = int(rm.group(1) or 5)
            if sep:
                raise ValueError(where + 'rating does not take options; use "rating 1-5"')
            if rating_max < 2 or rating_max > 10:
                raise ValueError(where + 'rating scale must be between 1-2 and 1-10')
        else:
            qtype = ALIASES.get(name, name)
            if qtype not in TYPES:
                raise ValueError(where + 'unknown question type "%s". Use one of: %s' % (name, ', '.join(sorted(TYPES))))
            if qtype in CHOICE_TYPES:
                options = [o.strip() for o in opt_text.split('|') if o.strip()]
                if len(options) < 2:
                    raise ValueError(where + '%s needs at least 2 options, for example "%s: Red | Green"' % (qtype, qtype))
                if len(options) > MAX_OPTIONS:
                    raise ValueError(where + 'more than %d options' % MAX_OPTIONS)
                if any(len(o) > MAX_OPTION_LEN for o in options):
                    raise ValueError(where + 'an option is longer than %d characters' % MAX_OPTION_LEN)
                if len({o.casefold() for o in options}) != len(options):
                    raise ValueError(where + 'options must be unique')
            elif sep:
                raise ValueError(where + '%s does not take options' % qtype)
    if qtype == 'yesno':
        options = ['Yes', 'No']
    show_if = _resolve_if(if_token, where, questions) if if_token else None
    return {
        'id': 'q%d' % (len(questions) + 1),
        'label': label,
        'type': qtype,
        'required': required,
        'options': options,
        'ratingMax': rating_max,
        'showIf': show_if,
    }


def _schema_prop(q):
    t = q['type']
    prop = {'title': q['label']}
    if t in ('text', 'longtext'):
        prop['type'] = 'string'
        if t == 'longtext':
            prop['x-widget'] = 'textarea'
    elif t in ('email', 'date', 'url'):
        prop['type'] = 'string'
        prop['format'] = 'uri' if t == 'url' else t
    elif t == 'number':
        prop['type'] = 'number'
    elif t == 'multichoice':
        prop['type'] = 'array'
        prop['items'] = {'type': 'string', 'enum': list(q['options'])}
        prop['uniqueItems'] = True
    elif t == 'rating':
        prop.update({'type': 'integer', 'minimum': 1, 'maximum': q['ratingMax']})
    else:
        prop.update({'type': 'string', 'enum': list(q['options'])})
    if q['showIf']:
        prop['x-showIf'] = dict(q['showIf'])
    return prop


def _survey_element(q, by_id):
    t = q['type']
    el = {'type': SURVEY_TYPES[t], 'name': q['id'], 'title': q['label']}
    if t in ('email', 'number', 'date', 'url'):
        el['inputType'] = t
    if t in ENUM_TYPES:
        el['choices'] = list(q['options'])
    if t == 'rating':
        el['rateMin'] = 1
        el['rateMax'] = q['ratingMax']
    if q['required']:
        el['isRequired'] = True
    if q['showIf']:
        s = q['showIf']
        multi = by_id[s['question']]['type'] == 'multichoice'
        if s['operator'] == '=':
            op = 'contains' if multi else '='
        else:
            op = 'notcontains' if multi else '<>'
        quoted = s['value'].replace(chr(39), chr(92) + chr(39))
        el['visibleIf'] = '{' + s['question'] + '} ' + op + ' ' + chr(39) + quoted + chr(39)
    return el


def _render_question(q):
    e = htmllib.escape
    qid, t = q['id'], q['type']
    req = ' required' if q['required'] else ''
    star = " <span class='req'>*</span>" if q['required'] else ''
    label = e(q['label']) + star
    attrs = ''
    if q['showIf']:
        s = q['showIf']
        attrs = " data-if-q='%s' data-if-op='%s' data-if-val='%s'" % (e(s['question']), e(s['operator']), e(s['value']))
    if t in ('text', 'email', 'number', 'date', 'url'):
        body = "<label for='%s'>%s</label><input type='%s' id='%s' name='%s'%s>" % (qid, label, t, qid, qid, req)
    elif t == 'longtext':
        body = "<label for='%s'>%s</label><textarea id='%s' name='%s' rows='4'%s></textarea>" % (qid, label, qid, qid, req)
    elif t == 'dropdown':
        opts = ''.join("<option value='%s'>%s</option>" % (e(o), e(o)) for o in q['options'])
        body = "<label for='%s'>%s</label><select id='%s' name='%s'%s><option value=''>Select...</option>%s</select>" % (qid, label, qid, qid, req, opts)
    else:
        if t == 'multichoice':
            kind, req = 'checkbox', ''
        else:
            kind = 'radio'
        if t == 'rating':
            values = [str(i) for i in range(1, q['ratingMax'] + 1)]
        else:
            values = q['options']
        inputs = ''.join("<label><input type='%s' name='%s' value='%s'%s> %s</label>" % (kind, qid, e(v), req, e(v)) for v in values)
        body = '<fieldset><legend>%s</legend>%s</fieldset>' % (label, inputs)
    return "<div class='field'%s>%s</div>" % (attrs, body)


def _render_html(title, description, submit_label, questions):
    e = htmllib.escape
    parts = ["<form id='generated-form' method='post'>", '<h1>%s</h1>' % e(title)]
    if description:
        parts.append('<p>%s</p>' % e(description))
    for q in questions:
        parts.append(_render_question(q))
    parts.append("<button type='submit'>%s</button>" % e(submit_label))
    parts.append('</form>')
    if any(q['showIf'] for q in questions):
        parts.append(SCRIPT)
    return '\n'.join(parts)


def run(data: dict) -> list[dict]:
    if not isinstance(data, dict):
        raise ValueError('input must be an object')
    title = _text(data, 'title', '', 200, required=True)
    description = _text(data, 'description', '', 1000)
    submit_label = _text(data, 'submitLabel', 'Submit', 50, required=True)
    outline = data.get('outline')
    if not isinstance(outline, str) or not outline.strip():
        raise ValueError('"outline" must be a non-empty string with one question per line')
    if len(outline) > MAX_OUTLINE:
        raise ValueError('"outline" is longer than %d characters' % MAX_OUTLINE)

    questions = []
    for lineno, raw in enumerate(outline.splitlines(), 1):
        if not raw.strip():
            continue
        if len(questions) >= MAX_QUESTIONS:
            raise ValueError('more than %d questions' % MAX_QUESTIONS)
        questions.append(_parse_line(raw, lineno, questions))
    if not questions:
        raise ValueError('"outline" contains no questions')

    by_id = {q['id']: q for q in questions}
    required_ids = [q['id'] for q in questions if q['required']]
    schema = {
        '$schema': 'https://json-schema.org/draft/2020-12/schema',
        'title': title,
        'type': 'object',
        'properties': {q['id']: _schema_prop(q) for q in questions},
    }
    if description:
        schema['description'] = description
    if required_ids:
        schema['required'] = required_ids
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise ValueError('generated JSON Schema is invalid: %s' % exc.message)

    survey = {'title': title}
    if description:
        survey['description'] = description
    survey['pages'] = [{'name': 'page1', 'elements': [_survey_element(q, by_id) for q in questions]}]

    return [{
        'status': 'ok',
        'title': title,
        'questionCount': len(questions),
        'requiredCount': len(required_ids),
        'questions': questions,
        'jsonSchema': schema,
        'surveyJson': survey,
        'html': _render_html(title, description, submit_label, questions),
    }]
