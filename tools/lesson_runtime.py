"""Pure lesson delivery and assessment contracts, without persistence or API calls."""
import re
import unicodedata

from tools.curriculum import require

OUTCOMES = {'correct', 'partial', 'incorrect', 'uncertain', 'notObserved'}


def learner_payload(blueprint, turn=0):
    content = blueprint['content']
    require(content.get('contractVersion') == 2, 'Unsupported lesson delivery contract')
    result = {'id': blueprint['id'], 'skill': blueprint['skill'], 'kind': blueprint['kind'],
              'prompt': content['prompt'], 'estimatedMinutes': blueprint['estimatedMinutes']}
    if 'stimulus' in content['learnerVisibleFields'] and blueprint['skill'] != 'listening':
        result['stimulus'] = content['stimulus']
    if blueprint['skill'] == 'speaking':
        require(type(turn) is int and 0 <= turn < content['exchanges'], 'Invalid speaking turn')
        result.update(turn=turn, exchanges=content['exchanges'], tutorPrompt=content['tutorPrompts'][turn])
    if blueprint['skill'] == 'listening':
        result['audioRequired'] = True
    if blueprint['assessment'] == 'deterministic':
        result['responseKeys'] = list(dict.fromkeys(q['responseKey'] for q in content['questions']))
    return result


def normalise(value, mode):
    require(isinstance(value, str), 'Answer must be text')
    value = unicodedata.normalize('NFC', value).strip()
    if mode == 'phone':
        return re.sub(r'[\s()\-]', '', value)
    if mode == 'email':
        local, separator, domain = value.partition('@')
        return local + separator + domain.lower()
    require(mode == 'text', 'Unknown normalisation')
    # lower() preserves ß vs ss and umlauts. Do not strip meaningful punctuation.
    return ' '.join(value.lower().split()).rstrip('.!?')


def grade_fixed(blueprint, answers, *, assisted=False):
    require(blueprint['assessment'] == 'deterministic', 'Model assessment required')
    questions = blueprint['content']['questions']
    require(isinstance(answers, dict), 'Answers must use response keys')
    require(set(answers) <= {q['responseKey'] for q in questions}, 'Unknown response key')
    observations = []
    for question in questions:
        raw = answers.get(question['responseKey'], '')
        value = normalise(raw, question['normalisation'])
        accepted = {normalise(a, question['normalisation']) for a in question['acceptedAnswers']}
        reading_phrase = blueprint['content'].get('id', '').endswith('-read')
        short_reading_answer = reading_phrase and any(
            len(value) >= 3 and (item in value or value in item) for item in accepted)
        outcome = ('notObserved' if not raw.strip() else
                   'correct' if value in accepted or short_reading_answer
                   else question['unmatchedOutcome'])
        observations.append({'targetId': question['targetId'], 'facet': question['facet'],
            'skill': blueprint['skill'], 'outcome': outcome, 'assisted': assisted})
    return observations


def validate_model_assessment(blueprint, assessment, *, assisted=False):
    """Reject extra targets, missing/duplicate facets, and model-supplied progress."""
    require(isinstance(assessment, dict) and set(assessment) == {'feedback', 'observations'}, 'Invalid assessment fields')
    require(isinstance(assessment['feedback'], str) and len(assessment['feedback']) <= 1200, 'Invalid feedback')
    expected = {(r['targetId'], r['facet']) for r in blueprint['targetRubrics']}
    require(isinstance(assessment['observations'], list), 'Invalid observations')
    observed, result = set(), []
    for observation in assessment['observations']:
        require(isinstance(observation, dict) and set(observation) == {'targetId', 'facet', 'outcome'}, 'Invalid observation fields')
        require(all(isinstance(value, str) for value in observation.values()), 'Observation values must be text')
        pair = (observation['targetId'], observation['facet'])
        require(pair in expected and pair not in observed, 'Undeclared or duplicate evidence')
        require(observation['outcome'] in OUTCOMES, 'Invalid outcome')
        observed.add(pair)
        result.append(dict(observation, skill=blueprint['skill'], assisted=assisted))
    require(observed == expected, 'Missing evidence; use notObserved when appropriate')
    # Missing evidence is not a learner mistake. Do not rely on prompting to
    # stop a model from correcting a valid alternative solely to elicit a form.
    outcomes = {row['outcome'] for row in result}
    feedback = assessment['feedback']
    feedback_source = 'model'
    if 'correct' in outcomes and outcomes <= {'correct', 'notObserved'}:
        feedback = 'Your answer works. Nicely done.'
        feedback_source = 'success-template'
    elif outcomes == {'notObserved'}:
        feedback = 'You can try again with invented details, or skip this one.'
        feedback_source = 'unobserved-template'
    return {'feedback': feedback, 'feedbackSource': feedback_source, 'observations': result}
