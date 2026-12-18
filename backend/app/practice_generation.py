"""Mandatory Gemini generation for non-reading practice lessons."""
import json

from tools.gemini_probe import local_config, send_request


class PracticeGenerationUnavailable(Exception):
    pass


def _text(value, name, maximum=2400):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f'Generated {name} is missing or too long.')
    return value.strip()


def _validate(data, blueprints, skill, context):
    if not isinstance(data, dict) or set(data) != {'title', 'items'}:
        raise ValueError('Generated practice must contain title and items.')
    title = _text(data['title'], 'title', 120)
    items = data['items']
    if not isinstance(items, list) or len(items) != len(blueprints):
        raise ValueError('Generated practice returned the wrong number of items.')
    expected = {bp['id']: bp for bp in blueprints}
    seen = set()
    generated = []
    for item in items:
        if not isinstance(item, dict) or set(item) != {'blueprintId', 'prompt', 'stimulus', 'audioText', 'acceptedAnswer'}:
            raise ValueError('Generated practice item has invalid fields.')
        bid = item['blueprintId']
        if bid not in expected or bid in seen:
            raise ValueError('Generated practice returned an undeclared or duplicate exercise.')
        prompt = _text(item['prompt'], 'prompt', 800)
        stimulus = item['stimulus'] if item['stimulus'] is None else _text(item['stimulus'], 'stimulus', 1600)
        audio = item['audioText'] if item['audioText'] is None else _text(item['audioText'], 'audio', 1600)
        accepted = item['acceptedAnswer'] if item['acceptedAnswer'] is None else _text(item['acceptedAnswer'], 'accepted answer', 300)
        if skill in {'listening', 'speaking'} and not audio:
            raise ValueError('Generated audio script is missing.')
        if skill == 'listening' and audio.casefold() in prompt.casefold():
            raise ValueError('Listening prompt must not reveal the audio transcript.')
        if skill in {'listening', 'vocabulary'} and not accepted:
            raise ValueError('Generated accepted answer is missing.')
        if skill == 'writing' and stimulus:
            raise ValueError('Writing generation must not return a fixed answer stimulus.')
        bp = json.loads(json.dumps(expected[bid]))
        bp['content']['prompt'] = prompt
        bp['content']['stimulus'] = stimulus
        bp['content']['serverOnly'] = dict(bp['content'].get('serverOnly') or {}, generatedAudioText=audio)
        if accepted:
            bp['content']['serverOnly']['acceptedAnswers'] = [accepted]
            for question in bp['content'].get('questions', []):
                question['acceptedAnswers'] = [accepted]
        if skill == 'speaking':
            bp['content']['tutorPrompts'] = [audio]
        generated.append(bp)
        seen.add(bid)
    return {'title': title, 'blueprints': generated, 'level': context['level'],
            'context': {key: context[key] for key in ('mode', 'level', 'topicId', 'topicTitle') if key in context},
            'source': 'generated', 'schemaVersion': 1}


def generate_practice(blueprints, skill, context):
    config = local_config()
    if not config.get('GEMINI_API_KEY') or not config.get('GEMINI_MODEL'):
        raise PracticeGenerationUnavailable('Gemini is not configured. This practice set was not created.')
    if not blueprints:
        raise PracticeGenerationUnavailable('No exercises are available for this practice set.')
    focus = context.get('topicTitle') if context.get('mode') == 'topic' else f"general {context['level']} practice"
    if skill == 'writing':
        instruction = 'Create one short beginner German writing task. The learner must produce an original response; do not include a model answer or fixed stimulus.'
    elif skill == 'listening':
        instruction = ('Create a short natural German audio script and one question for each exercise. '
                       'The learner sees only the question and hears the separate audio script. '
                       'Write the question as a brief task instruction only; never paste, quote, translate, '
                       'summarize or append the audio script or its answer in prompt. The script must contain '
                       'the answer and must be suitable for browser text-to-speech.')
    elif skill == 'speaking':
        instruction = 'Create a short natural German role-play prompt and audio tutor prompt for each exercise. The learner must produce an original spoken response.'
    else:
        instruction = 'Create one concise vocabulary question for each exercise, based on the supplied vocabulary target. Do not include the answer.'
    schema = {'type': 'object', 'properties': {'title': {'type': 'string'}, 'items': {'type': 'array', 'items': {
        'type': 'object', 'properties': {key: {'type': ['string', 'null']} for key in ('blueprintId', 'prompt', 'stimulus', 'audioText', 'acceptedAnswer')},
        'required': ['blueprintId', 'prompt', 'stimulus', 'audioText', 'acceptedAnswer'], 'additionalProperties': False}}},
        'required': ['title', 'items'], 'additionalProperties': False}
    instructions = (f'You generate original {skill} practice for German learners at CEFR {context["level"]}. '
                    f'The focus is {focus!r}. {instruction} Return exactly one item per supplied blueprintId. '
                    'Never return explanations, grading, translations, answer keys, or progress judgments. '
                    'Use the declared blueprint IDs exactly once. For listening and vocabulary, acceptedAnswer must be the exact answer the learner should enter; for writing and speaking it must be null.')
    payload = {'context': context, 'skill': skill, 'blueprints': [
        {'blueprintId': bp['id'], 'criterion': bp['targetRubrics'][0]['criterion'],
         'targetId': bp['targetRubrics'][0]['targetId'], 'existingPrompt': bp['content']['prompt']}
        for bp in blueprints]}
    body = {'systemInstruction': {'parts': [{'text': instructions}]},
            'contents': [{'role': 'user', 'parts': [{'text': json.dumps(payload, ensure_ascii=False)}]}],
            'generationConfig': {'candidateCount': 1, 'maxOutputTokens': 4096,
                                 'responseMimeType': 'application/json', 'responseJsonSchema': schema}}
    try:
        response = send_request(config['GEMINI_MODEL'], config['GEMINI_API_KEY'], body)
        candidate = response['candidates'][0]
        if candidate.get('finishReason') != 'STOP':
            raise ValueError('Gemini returned an incomplete practice set.')
        text = ''.join(part.get('text', '') for part in candidate['content']['parts'] if not part.get('thought'))
        result = _validate(json.loads(text), blueprints, skill, context)
        result['model'] = config['GEMINI_MODEL']
        result['usage'] = {key: value for key, value in response.get('usageMetadata', {}).items()
                           if key.endswith('TokenCount') and type(value) is int}
        return result
    except PracticeGenerationUnavailable:
        raise
    except (ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError):
        raise PracticeGenerationUnavailable(f'Gemini could not create this {skill} practice set. Please try again.') from None
