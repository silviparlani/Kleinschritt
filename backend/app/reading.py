"""One bounded generation call for an original passage and scoped questions."""
import json
import hashlib
import logging
import re
from copy import deepcopy

from tools.gemini_probe import local_config, send_request
from tools.lesson_runtime import normalise


class ReadingUnavailable(Exception):
    pass


LOGGER = logging.getLogger(__name__)
LEVEL_GUIDES = {
    'A1': {'minWords': 90, 'maxWords': 130,
           'instruction': 'Use concrete high-frequency language, mostly simple present tense, short main clauses, and familiar everyday connectors such as und, aber and dann.'},
    'A2': {'minWords': 120, 'maxWords': 170,
           'instruction': 'Use familiar everyday language, connected sentences, common modal verbs and occasional Perfekt where context makes it clear.'},
    'B1': {'minWords': 170, 'maxWords': 220,
           'instruction': 'Use clear connected prose, common subordinate clauses and everyday opinion or reason language without specialist vocabulary.'},
}


def fallback_reading(blueprints, context=None):
    """Return a safe authored passage when provider JSON cannot be validated."""
    passage = ('Am Montag geht Nila in einen Deutschkurs in Berlin. Vor der Tür trifft sie Alex. '
               'Sie sagt: „Hallo! Ich heiße Nila.“ Nila wohnt in Bonn und kommt aus Indien. '
               'Nila spricht Hindi und ein bisschen Deutsch. Alex fragt: „Wie geht es dir?“ '
               'Nila antwortet: „Gut, danke.“ Die Lehrerin fragt Alex: „Wie heißen Sie?“ '
               'Nila sagt: „Bitte langsamer.“ Für das Formular notiert Alex die Telefonnummer '
               'null, eins, zwei, zwei, eins, null und die E-Mail-Adresse mila Punkt rao at example Punkt com. '
               'Auf dem Blatt steht: der Name. Nach dem Kurs sagt Alex: „Tschüs!“')
    variants = [
        ' Am Ende schreibt Nila die neuen Wörter in ihr Heft.',
        ' Danach trinken Nila und Alex zusammen einen Kaffee.',
        ' Vor dem Heimweg verabschieden sich beide freundlich.',
    ]
    seed = str((context or {}).get('variantSeed', ''))
    if seed:
        digest = hashlib.sha256(seed.encode()).digest()
        passage += variants[int.from_bytes(digest[:2], 'big') % len(variants)]
    records = {
        'greet-read': ('', 'Tschüs', 'Nach dem Kurs sagt Alex: „Tschüs!“'),
        'residence-read': ('Nila', 'Bonn', 'Nila wohnt in Bonn und kommt aus Indien.'),
        'language-read': ('Nila', 'Deutsch', 'Nila spricht Hindi und ein bisschen Deutsch.'),
        'wellbeing-read': ('Nila', 'Gut', 'Nila antwortet: „Gut, danke.“'),
        'register-read': ('', 'Wie heißen Sie?', 'Die Lehrerin fragt Alex: „Wie heißen Sie?“'),
        'reference-read': ('', 'Alex', 'Vor der Tür trifft sie Alex.'),
        'phone-read': ('', 'null, eins, zwei, zwei, eins, null', 'Alex die Telefonnummer null, eins, zwei, zwei, eins, null'),
        'email-read': ('', 'mila Punkt rao at example Punkt com', 'die E-Mail-Adresse mila Punkt rao at example Punkt com'),
        'labels-read': ('', 'der Name', 'Auf dem Blatt steht: der Name.'),
        'repair-read': ('', 'Bitte langsamer', 'Nila sagt: „Bitte langsamer.“'),
    }
    questions = []
    for bp in blueprints:
        content_id = bp['content']['id']
        person, answer, evidence = records.get(content_id, ('', 'Hallo', 'Vor der Tür sagt Nila: „Hallo!“'))
        questions.append({'blueprintId': bp['id'], 'person': person, 'answer': answer, 'evidence': evidence})
    title = 'Im Deutschkurs'
    if seed:
        title += f' · Set {int.from_bytes(seed.encode()[:2], "little") % 3 + 1}'
    return validate_reading({'title': title, 'passage': passage, 'questions': questions}, blueprints, context)


def validate_reading(data, blueprints, context=None):
    if not isinstance(data, dict) or set(data) != {'title', 'passage', 'questions'}:
        raise ValueError('Invalid reading structure')
    if not isinstance(data['title'], str) or not 1 <= len(data['title'].strip()) <= 120:
        raise ValueError('Invalid title')
    passage = data['passage']
    guide = LEVEL_GUIDES.get((context or {}).get('level'))
    # Prompt for the target range, but tolerate a small bounded miss rather
    # than discarding an otherwise coherent passage and wasting another call.
    minimum, maximum = ((max(60, guide['minWords'] - 20), guide['maxWords'] + 20)
                        if guide else (80, 220))
    if not isinstance(passage, str) or not minimum <= len(passage.split()) <= maximum or len(passage) > 3000:
        raise ValueError('Passage must be a short complete text')
    questions = data['questions']
    if not isinstance(questions, list) or len(questions) != len(blueprints):
        raise ValueError('Missing questions')
    expected = {b['id']: b for b in blueprints}
    seen, adapted = set(), {}
    for question_index, q in enumerate(questions):
        if not isinstance(q, dict) or set(q) != {'blueprintId', 'person', 'answer', 'evidence'}:
            raise ValueError('Invalid question fields')
        if not all(isinstance(v, str) for v in q.values()) or not all(q[k].strip() for k in ('blueprintId', 'answer', 'evidence')):
            raise ValueError('Invalid question values')
        bid = q['blueprintId']
        if bid not in expected or bid in seen:
            raise ValueError('Undeclared or duplicate question')
        if len(q['person']) > 60 or len(q['answer']) > 180 or len(q['evidence']) > 600:
            raise ValueError('Question too long')
        # Providers sometimes normalize smart quotes/whitespace or return a
        # sentence with surrounding punctuation changed. Compare normalized
        # text as well as the exact form so valid generated exercises are not
        # discarded solely for formatting differences.
        normalized_answer = normalise(q['answer'], 'text')
        normalized_evidence = normalise(q['evidence'], 'text')
        normalized_passage = normalise(passage, 'text')
        # Repair a common provider mistake: it returns a valid answer but an
        # evidence sentence with slightly paraphrased punctuation/spacing.
        # Use the passage's own sentence containing the answer so assessment
        # remains grounded in text the learner actually saw.
        if normalized_answer in normalized_passage and normalized_evidence not in normalized_passage:
            sentences = re.split(r'(?<=[.!?])\s+', passage.strip())
            matching = [sentence for sentence in sentences
                        if normalized_answer in normalise(sentence, 'text')]
            if matching:
                q['evidence'] = matching[0]
                normalized_evidence = normalise(q['evidence'], 'text')
        if normalized_answer not in normalized_evidence or normalized_evidence not in normalized_passage:
            raise ValueError('Answer must be supported by an exact passage quote')
        content_id = expected[bid]['content']['id']
        answer, evidence, person = q['answer'], q['evidence'], q['person'].strip()
        if content_id in {'residence-read', 'language-read', 'wellbeing-read'}:
            if not re.fullmatch(r"[A-Za-zÀ-ž][A-Za-zÀ-ž -]{0,59}", person) or person.casefold() not in evidence.casefold():
                raise ValueError('Question subject must occur in its evidence')
        if content_id == 'residence-read':
            if not re.search(r'\bwohn(?:e|t|en|st)\b', evidence, re.I):
                raise ValueError('Residence evidence must explicitly state where someone lives')
            prompt = f'In which city does {person} live?'
        elif content_id == 'language-read':
            if not re.search(r'\b(?:spricht|spreche|sprechen|antwortet|antworten)\b', evidence, re.I):
                raise ValueError('Language evidence must explicitly state language use')
            prompt = f'Which language does {person} use?'
            if 'bisschen' in evidence.lower():
                prompt = f'Which language does {person} speak a little?'
        elif content_id == 'wellbeing-read':
            prompt = f'How does {person} say they feel?' if not person.lower().startswith(('die ', 'der ', 'das ')) else 'What does the person say about how they feel?'
        elif content_id == 'register-read':
            if not re.search(r'\b(?:Sie|Ihnen)\b', answer) or '?' not in answer:
                raise ValueError('Formal-address answer must be a formal question')
            prompt = 'Which question uses formal address?'
        elif content_id == 'reference-read':
            if not re.search(r'\b[sS]ie\b', evidence):
                raise ValueError('Pronoun evidence must include singular sie')
            prompt = f'Who does “sie” refer to in this excerpt?\n{evidence}'
        elif content_id == 'greet-read':
            if not re.search(r'tschüss?|wiedersehen|bis (?:bald|morgen|später)', answer, re.I):
                raise ValueError('Answer must be a goodbye expression')
            prompt = 'Which expression is used to say goodbye?'
        elif content_id == 'repair-read':
            if 'langsamer' not in answer.lower():
                raise ValueError('Answer must request slower speech')
            prompt = 'Which phrase asks someone to speak more slowly?'
        elif content_id == 'phone-read':
            prompt = 'Which phone number or digit sequence is mentioned?'
        elif content_id == 'email-read':
            prompt = 'Which email address or address detail is mentioned?'
        elif content_id == 'labels-read':
            prompt = 'Which label or short written detail appears in the passage?'
        else:
            raise ValueError('Unsupported reading target')
        bp = deepcopy(expected[bid])
        # Keep canonical target/facet and variant-family identities. Model output
        # cannot introduce targets, award mastery or inflate family diversity.
        variants = (
            ' Copy a short word or phrase from the passage.',
            ' Find the exact word or phrase in the passage that answers this.',
            ' Answer using a short phrase from the passage and explain what it refers to.'
        )
        bp['content']['prompt'] = prompt + variants[question_index % len(variants)]
        bp['content']['stimulus'] = passage
        bp['content']['serverOnly'] = {'acceptedAnswers': [q['answer']], 'evidence': q['evidence']}
        for question in bp['content']['questions']:
            question.update(prompt=bp['content']['prompt'], acceptedAnswers=[q['answer']], unmatchedOutcome='uncertain')
        adapted[bid] = bp
        seen.add(bid)
    return {'title': data['title'].strip(), 'passage': passage.strip(), 'source': 'generated',
        'level': (context or {}).get('level', 'A1'), 'schemaVersion': 2, 'blueprints': adapted}


def generate_reading(blueprints, context=None):
    config = local_config()
    if not config.get('GEMINI_API_KEY') or not config.get('GEMINI_MODEL'):
        raise ReadingUnavailable('Reading generation needs the Gemini key and model configured on this Mac.')
    question_schema = {'type': 'object', 'properties': {name: {'type': 'string'} for name in ('blueprintId', 'person', 'answer', 'evidence')},
                       'required': ['blueprintId', 'person', 'answer', 'evidence'], 'additionalProperties': False}
    question_count = len(blueprints)
    if not 1 <= question_count <= 10:
        raise ReadingUnavailable('This practice set is not ready yet.')
    context = context or {'mode': 'general', 'level': 'A1', 'topicTitle': 'Everyday introductions'}
    level = context.get('level', 'A1')
    guide = LEVEL_GUIDES.get(level, LEVEL_GUIDES['A1'])
    topic_title = context.get('topicTitle', 'Everyday introductions')
    schema = {'type': 'object', 'properties': {'title': {'type': 'string'}, 'passage': {'type': 'string', 'minLength': 350, 'maxLength': 2600, 'description': f'{guide["minWords"]}–{guide["maxWords"]} German words in 2–4 paragraphs; a complete short text'},
              'questions': {'type': 'array', 'items': question_schema, 'minItems': question_count, 'maxItems': question_count}},
              'required': ['title', 'passage', 'questions'], 'additionalProperties': False}
    instructions = (
        f'Write an ORIGINAL coherent German reading passage at CEFR {level}. '
        f'Use generation variation marker {context.get("variantSeed", "default")} to create a fresh scenario and wording; do not reuse a previous set. '
        f'Use {guide["minWords"]}–{guide["maxWords"]} words in 2–4 short paragraphs. {guide["instruction"]} '
        f'The exercise focus is “{topic_title}”. Keep every assessed fact relevant to that focus. '
        'Create a small narrative or practical exchange set in everyday life in Germany, not a list of unrelated examples. '
        'Give a short German title. Do not claim this is a literary quotation or copied from a website. '
        f'Create exactly {question_count} answer/evidence record(s): one per supplied blueprintId, assessing only its criterion. The app will supply the question wording. '
        'Every record must refer to THIS passage and have a clear, unambiguous short answer copied verbatim from it. '
        'Include an exact supporting quote as evidence, copied verbatim from passage. Evidence MUST contain the answer. '
        'For a pronoun question use singular sie, and state the relevant person unambiguously. Quote multiple consecutive sentences if needed so evidence contains BOTH the person name and the pronoun. '
        'For slower-speech questions specifically use a request to slow down, not repeat. '
        'For residence explicitly state a named person wohnt in a city, not where they walk or visit. For language explicitly state a named person speaks ein bisschen of a language. For wellbeing explicitly quote how a named person says they feel. Set person to that name, also present in evidence. Other records can use an empty person string. For formal address, answer must be a full question with Sie or Ihnen. '
        'Do not add lessons, translations, slogans, advice or progress judgments. Refer to only one person with singular sie in the pronoun evidence. Ensure the passage contains every required fact before producing records.')
    constraints = [{'blueprintId': b['id'], 'criterion': b['targetRubrics'][0]['criterion'],
                    'exampleQuestionType': b['content']['prompt']} for b in blueprints]
    body = {'systemInstruction': {'parts': [{'text': instructions}]},
            'contents': [{'role': 'user', 'parts': [{'text': instructions + '\n\nQuestion targets:\n' + json.dumps(constraints) + f'\n\nBefore returning: count {guide["minWords"]}–{guide["maxWords"]} German words, use paragraph breaks, verify each answer occurs in its supporting quote, and include all {question_count} question(s).'}]}],
            'generationConfig': {'candidateCount': 1, 'maxOutputTokens': 4096,
                                 'responseMimeType': 'application/json', 'responseJsonSchema': schema}}
    try:
        response = send_request(config['GEMINI_MODEL'], config['GEMINI_API_KEY'], body)
        candidate = response['candidates'][0]
        if candidate.get('finishReason') != 'STOP':
            raise ValueError('Incomplete generation')
        text = ''.join(p.get('text', '') for p in candidate['content']['parts'] if not p.get('thought'))
        result = validate_reading(json.loads(text), blueprints, context)
        result['level'] = level
        result['context'] = {key: context[key] for key in ('mode', 'level', 'topicId', 'topicTitle') if key in context}
        result['model'] = config['GEMINI_MODEL']
        result['usage'] = {k: v for k, v in response.get('usageMetadata', {}).items() if k.endswith('TokenCount') and type(v) is int}
        return result
    except (ValueError, KeyError, IndexError, TypeError) as error:
        LOGGER.warning('Generated reading rejected by bounded validation: %s', error)
        # No raw provider response, secret, or generated answer key is exposed.
        # Keep the learner moving with a bounded authored passage instead of
        # turning one malformed provider response into a dead end.
        try:
            fallback = fallback_reading(blueprints, context)
            fallback['fallback'] = True
            return fallback
        except (ValueError, KeyError, IndexError, TypeError):
            raise ReadingUnavailable('The passage did not pass the exercise checks. Your progress is safe. Try again.') from None
