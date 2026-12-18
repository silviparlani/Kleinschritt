"""Local learning service: generated lessons, tutor, assessments and progress."""
import hashlib
import inspect
import json
from copy import deepcopy
from threading import Lock
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from tools.compile_unit import ROOT, compile_unit
from tools.lesson_runtime import grade_fixed, learner_payload
from backend.app.learning import introduced, readiness, schedule, study_day, mastered_target, topic_mastery
from backend.app.reading import ReadingUnavailable, generate_reading
from backend.app.introductions import (INTRO_PROMPT_VERSION, IntroductionUnavailable,
                                        answer_introduction_question, generate_introduction)
from backend.app.assessment import (AssessmentUnavailable, grade_audio_response, grade_mastery_text_responses,
                                    grade_open_response)
from backend.app.practice_generation import PracticeGenerationUnavailable, generate_practice

OWNER = 'local-preview'
TEACHING = {
    'greet-read': ('Hello and goodbye', 'Hallo and Guten Tag begin an exchange. Tschüs and Auf Wiedersehen are ways to say goodbye.', 'Hallo, Lea! · Tschüs, bis bald!'),
    'residence-read': ('Where someone lives', 'Look for wohnen to find where someone lives. Ich wohne in … means “I live in …”.', 'Ich wohne in Berlin.'),
    'language-read': ('A little German', 'Spricht means “speaks”. Ein bisschen means “a little”. Look for the language next to that phrase.', 'Ich spreche ein bisschen Deutsch.'),
    'wellbeing-read': ('How are you?', 'Gut means “well”. Nicht so gut means “not so well”. A short answer is enough.', 'Wie geht es dir? · Gut, danke.'),
    'register-read': ('Polite introductions', 'Use Sie for formal address. Du is informal, for someone you know or when you agree to use it.', 'Wie heißen Sie? · Wie heißt du?'),
    'reference-read': ('Following who is speaking', 'Er means “he”; sie can mean “she”. Follow the named person and the context in the passage.', 'Das ist Lena. Sie wohnt in Hamburg.'),
    'repair-read': ('Ask for a slower pace', 'You can ask someone to slow down with Bitte langsamer. You do not need to understand everything at once.', 'Bitte langsamer. · Können Sie das wiederholen?'),
}

LISTENING_AUDIO = {
    'greet-listen': (
        'Auf Wiedersehen! Bis morgen.',
        'Der Kurs ist jetzt zu Ende. Auf Wiedersehen, und bis morgen!',
        'Es war schön, dich kennenzulernen. Ich muss jetzt gehen. Auf Wiedersehen und einen schönen Abend!'),
    'origin-listen': (
        'Ich wohne in Köln. Ich komme aus Indien.',
        'Hallo, ich heiße Nila. Ich wohne jetzt in Köln, aber ich komme aus Indien.',
        'Ich lebe seit kurzem in Köln. Meine Familie wohnt noch in Delhi, denn ich komme ursprünglich aus Indien.'),
    'wellbeing-listen': (
        'Hallo! Wie geht es dir? Es geht.',
        'Guten Morgen! Wie geht es dir heute? Es geht, aber ich bin ein bisschen müde.',
        'Danke der Nachfrage. Heute geht es, obwohl ich schlecht geschlafen habe. Morgen ist es bestimmt besser.'),
    'question-listen': (
        'Hallo! Woher kommst du?',
        'Schön, dich kennenzulernen. Woher kommst du?',
        'Ich wohne in Hamburg und komme aus Spanien. Und du, woher kommst du?'),
    'alphabet-listen': (
        'Mein Name ist Mila. Ich buchstabiere: M, I, L, A.',
        'Der Vorname ist Mila. Bitte schreiben Sie: M, I, L, A.',
        'Ich buchstabiere meinen Vornamen langsam für das Formular: M, I, L, A.'),
    'digits-listen': (
        'Die ersten Ziffern sind null, zwei, eins.',
        'Bitte notieren Sie drei Ziffern: null, zwei, eins.',
        'Für die Telefonnummer fehlen noch die ersten drei Ziffern. Sie lauten null, zwei, eins.'),
    'phone-listen': (
        'Meine Nummer ist null, eins, zwei, zwei, eins, null.',
        'Bitte notieren Sie meine Telefonnummer: null, eins, zwei, zwei, eins, null.',
        'Ich wiederhole die Telefonnummer noch einmal langsam: null, eins, zwei, zwei, eins, null.'),
    'email-listen': (
        'Meine E-Mail-Adresse ist mila Punkt rao at example Punkt com.',
        'Bitte schreiben Sie an mila Punkt rao at example Punkt com.',
        'Für die Anmeldung brauchen Sie meine Adresse. Sie lautet mila Punkt rao at example Punkt com.'),
    'sound-listen': (
        'Sie.',
        'Entschuldigung, kommen Sie bitte herein.',
        'Guten Morgen. Kommen Sie bitte herein und nehmen Sie Platz.'),
    'repair-listen': (
        'Entschuldigung. Können Sie das bitte buchstabieren?',
        'Ich habe den Namen nicht verstanden. Können Sie das bitte buchstabieren?',
        'Der Nachname ist mir noch unklar. Könnten Sie ihn bitte noch einmal langsam buchstabieren?'),
}


class AppError(Exception):
    def __init__(self, code, message, status=409):
        self.code, self.message, self.status = code, message, status


def identity(target, facet, skill):
    return f'{target}|{facet}|{skill}'


class LearningService:
    def __init__(self, store, now=None, owner_id=OWNER):
        self.tutor_generator = answer_introduction_question
        self.introduction_generator = generate_introduction
        self.reading_generator = generate_reading
        self.assessment_generator = grade_open_response
        self.audio_assessment_generator = grade_audio_response
        self.mastery_assessment_generator = grade_mastery_text_responses
        self.practice_generator = generate_practice
        self.generation_lock = Lock()
        self.owner_id = owner_id
        self.store = store
        self.now = now or (lambda: datetime.now(timezone.utc))
        spec, base, inventory = [json.loads((ROOT / p).read_text()) for p in (
            'curriculum/units/a1-contact.spec.json', 'curriculum/course.v1.json', 'curriculum/inventory.v1.json')]
        self.course, self.inventory = compile_unit(spec, base, inventory)
        self.spec = spec
        # The bundled curriculum remains a safe fallback for local preview.
        # In Firebase mode, use the versioned Admin-SDK seed so content can be
        # updated without shipping a new frontend bundle.
        if getattr(store, 'is_cloud', False):
            try:
                shared_topics = store.shared_records('topics')
                shared_exercises = store.shared_records('exercises')
                if shared_topics and shared_exercises:
                    self.inventory['topics'] = shared_topics
                    self.course['blueprints'] = shared_exercises
            except Exception:
                # A temporary Firestore read failure must not prevent sign-in;
                # the bundled draft remains available as a safe fallback.
                pass
        self.bps = {b['id']: b for b in self.course['blueprints']}
        self.targets = {t['id']: t for t in self.course['targets']}
        self.expand_a1_practice()
        # Every A1 unit is now eligible for generated practice. The original
        # authored blueprints remain unchanged; generated topic blueprints are
        # additive wrappers used only to declare assessment targets.
        def is_authored_a1(bp):
            return bp['id'].startswith('a1-contact-')
        self.pool = [bp for bp in self.bps.values()
                     if is_authored_a1(bp) and bp['kind'] == 'practice' and bp['skill'] == 'reading']
        self.skill_pools = {
            skill: [bp for bp in self.bps.values()
                    if is_authored_a1(bp) and bp['kind'] == 'practice' and bp['skill'] == skill]
            for skill in ('listening', 'writing', 'speaking')
        }
        self.skill_pools['vocabulary'] = [self.bps[bid] for bid in (
            'a1-contact-noun-gender', 'a1-contact-noun-plural')]
        # Expand the two original noun exercises into the authored lexicon so
        # vocabulary practice does not loop over only Sprache and Name.
        gender_template = self.bps['a1-contact-noun-gender']
        plural_template = self.bps['a1-contact-noun-plural']
        for index, item in enumerate(self.spec.get('lexicon', [])):
            key = item['id']
            if key in {'sprache', 'name'}:
                continue
            target_id = f"noun-item-{key.encode().hex()}"
            mode = index % 3
            template = plural_template if mode == 1 and item.get('plural') else gender_template
            clone = deepcopy(template)
            clone['id'] = f'a1-contact-vocab-{key}'
            clone['content']['id'] = f'vocab-{key}'
            clone['targetRubrics'][0]['targetId'] = target_id
            clone['targetRubrics'][0]['itemKey'] = key
            if mode == 1 and item.get('plural'):
                clone['targetRubrics'][0]['facet'] = clone['content']['questions'][0]['facet'] = 'plural'
                prompt = f"Give the plural of {item['form']}."
                accepted = item['plural']
            elif mode == 2:
                clone['targetRubrics'][0]['facet'] = clone['content']['questions'][0]['facet'] = 'meaning'
                prompt = f"What does {item['form']} mean?"
                accepted = item['meaning']
            else:
                clone['targetRubrics'][0]['facet'] = clone['content']['questions'][0]['facet'] = 'gender'
                prompt = f"Supply the dictionary article for {item['form'].split(maxsplit=1)[-1]}."
                accepted = item['form'].split()[0]
            clone['content']['prompt'] = prompt
            clone['content']['questions'][0]['prompt'] = clone['content']['prompt']
            clone['content']['questions'][0]['acceptedAnswers'] = [accepted]
            clone['content']['serverOnly']['acceptedAnswers'] = clone['content']['questions'][0]['acceptedAnswers']
            self.bps[clone['id']] = clone
            self.skill_pools['vocabulary'].append(clone)

    def expand_a1_practice(self):
        """Create target/rubric declarations for every A1 inventory topic.

        The curriculum already contains the A1 topic inventory, but only the
        contact unit has authored exercises. Gemini supplies the learner-facing
        wording; these small declarations supply stable assessment identities
        and let every A1 topic use the same generated lesson pipeline.
        """
        a1_topics = [topic for topic in self.inventory['topics'] if topic.get('level') == 'A1']
        templates = {skill: (self.bps['a1-contact-noun-gender'] if skill == 'vocabulary' else
                             next(bp for bp in self.course['blueprints']
                                  if bp['skill'] == skill and bp['kind'] == 'practice'))
                     for skill in ('reading', 'listening', 'writing', 'speaking', 'vocabulary')}
        for topic in a1_topics:
            target_ids = list(topic.get('targetIds', []))
            if not target_ids:
                target_id = f"a1-topic-{topic['id'].encode('utf-8').hex()}"
                target_ids = [target_id]
                topic['targetIds'] = target_ids
                self.targets[target_id] = {'id': target_id, 'kind': 'communication',
                    'facets': ['meaning', 'production'], 'label': topic['label'],
                    'scope': topic.get('scope', ''), 'sourceIds': [], 'mappingType': 'editorial'}
            for skill in ('reading', 'listening', 'writing', 'speaking', 'vocabulary'):
                variant_count = 1 if skill == 'writing' else 10
                for variant in range(variant_count):
                    template = deepcopy(templates[skill])
                    key = f"{topic['id']}-{skill}-{variant + 1:02d}"
                    template['id'] = f'a1-generated-{key}'
                    template['unitId'] = topic['unitId']
                    template['objectiveId'] = f"{topic['unitId']}-generated-{skill}"
                    template['variantFamilyId'] = f'a1-generated-{topic["id"]}-{skill}-{variant + 1:02d}'
                    template['kind'] = 'practice'
                    template['content']['id'] = f'generated-{key}'
                    template['content']['prompt'] = f'Practise {topic["label"]}.'
                    template['content']['stimulus'] = None
                    template['content']['learnerVisibleFields'] = ['prompt']
                    facet = 'meaning' if skill in {'reading', 'listening'} else 'production'
                    template['targetRubrics'] = [{'targetId': target_ids[0], 'facet': facet,
                        'criterion': f'Communicate about {topic["label"]}.',
                        'anchors': {'correctWhen': f'The learner communicates appropriately about {topic["label"]}.'},
                        'results': ['correct', 'partial', 'incorrect', 'uncertain', 'notObserved'],
                        'authoringTargetId': topic['id'], 'itemKey': None}]
                    if skill in {'listening', 'vocabulary'}:
                        template['assessment'] = 'deterministic'
                        template['content']['questions'] = [{'id': 'q1', 'prompt': template['content']['prompt'],
                            'targetId': target_ids[0], 'facet': facet, 'responseKey': 'answer',
                            'acceptedAnswers': [], 'normalisation': 'text', 'unmatchedOutcome': 'uncertain'}]
                    else:
                        template['assessment'] = 'model'
                    self.bps[template['id']] = template
                    self.course['blueprints'].append(template)

    def cleanup(self, tx):
        now = self.now()
        for collection in ('introChats', 'introTutorRequests'):
            for record in tx.all(collection):
                if datetime.fromisoformat(record['expiresAt']) <= now:
                    tx.delete(collection, record['id'])
        for block in tx.all('blocks'):
            obsolete_reading = block.get('reading') and block['reading'].get('schemaVersion') != 2
            if block['status'] not in {'finished', 'expired'} and (datetime.fromisoformat(block['expiresAt']) <= now or obsolete_reading):
                block.update(status='expired', draft='', feedback=None, version=block['version'] + 1)
                block.pop('reading', None)
                tx.put('blocks', block['id'], block)

    def update_topic_progress(self, tx, block):
        """Persist one compact lesson score, not a second copy of attempts."""
        topic_id = block.get('topicId')
        if not topic_id or block.get('phase') != 'complete':
            return
        attempts = [a for a in tx.all('attempts') if a.get('id', '').startswith(f"{block['id']}:")]
        if not attempts:
            return
        if block.get('kind') == 'mastery-test':
            totals, corrects = {}, {}
            for attempt in attempts:
                skill = next((row.get('skill') for row in attempt.get('observations', [])), None)
                if skill:
                    totals[skill] = totals.get(skill, 0) + 1
                    corrects[skill] = corrects.get(skill, 0) + int(all(row.get('outcome') == 'correct' for row in attempt.get('observations', [])))
            scores = {skill: round(corrects[skill] / totals[skill], 3) for skill in totals}
            progress = tx.get('topicProgress', topic_id) or {'id': topic_id, 'ownerId': self.owner_id,
                'level': 'A1', 'status': 'in-progress', 'lessons': 0, 'recentScores': [], 'masteredPercent': 0}
            progress['testScores'] = scores
            progress['masteredPercent'] = round(sum(scores.values()) / 4 * 100) if len(scores) == 4 else 0
            if len(scores) == 4 and all(value > 0.8 for value in scores.values()):
                profile = tx.get('profiles', self.owner_id) or {'id': self.owner_id, 'ownerId': self.owner_id}
                profile['maintenanceTopics'] = list(dict.fromkeys(profile.get('maintenanceTopics', []) + [topic_id]))
                tx.put('profiles', self.owner_id, profile)
                tx.delete('topicProgress', topic_id)
            else:
                tx.put('topicProgress', topic_id, progress)
            return
        correct = sum(all(row.get('outcome') == 'correct' for row in a.get('observations', [])) for a in attempts)
        score = round(correct / len(attempts), 3)
        progress = tx.get('topicProgress', topic_id) or {'id': topic_id, 'ownerId': self.owner_id,
            'level': 'A1', 'status': 'in-progress', 'lessons': 0, 'recentScores': [], 'masteredPercent': 0}
        recent = (progress.get('recentScores', []) + [score])[-3:]
        progress.update(lessons=progress.get('lessons', 0) + 1, recentScores=recent,
                        masteredPercent=round(sum(recent) / len(recent) * 100))
        if len(recent) == 3 and all(value >= 0.8 for value in recent):
            profile = tx.get('profiles', self.owner_id) or {'id': self.owner_id, 'ownerId': self.owner_id}
            maintenance = list(dict.fromkeys(profile.get('maintenanceTopics', []) + [topic_id]))
            profile['maintenanceTopics'] = maintenance
            tx.put('profiles', self.owner_id, profile)
            tx.delete('topicProgress', topic_id)
        else:
            tx.put('topicProgress', topic_id, progress)

    def get_block(self, tx, bid):
        block = tx.get('blocks', bid)
        if not block or block['ownerId'] != self.owner_id:
            raise AppError('NOT_FOUND', 'This lesson could not be found.', 404)
        if block['curriculumVersion'] != self.course['version']:
            raise AppError('CURRICULUM_CHANGED', 'The preview curriculum changed. Start a new lesson; your recorded practice is safe.')
        return block

    def public_block(self, block):
        result = {k: block[k] for k in ('id', 'sessionId', 'version', 'status', 'phase', 'cursor', 'draft', 'reason', 'expiresAt')}
        if block.get('topicId'):
            result['topicId'] = block['topicId']
        skill = block.get('skill', 'reading')
        if block.get('kind') == 'mastery-test':
            skill = self.bps[block['blueprintIds'][block['cursor']]]['skill']
        titles = {'reading': 'Reading practice', 'listening': 'Listening practice',
                  'writing': 'Writing practice', 'speaking': 'Speaking practice',
                  'vocabulary': 'Vocabulary practice'}
        result.update(total=len(block['blueprintIds']), title=block.get('generatedTitle', titles.get(skill, 'Practice')), skill=skill, estimatedMinutes=5,
                      completed=len(block['blueprintIds']) if block['phase'] == 'complete' else block['cursor'] + (1 if block['phase'] == 'feedback' else 0), feedback=block.get('feedback'),
                      hasMore=block['cursor'] + 1 < len(block['blueprintIds']))
        if block.get('topicId'):
            topic, _ = self.introduction_topic(block['topicId'])
            result.update(practiceTopic=topic['label'], practiceLevel=topic['level'])
        elif block.get('practiceLevel'):
            result['practiceLevel'] = block['practiceLevel']
        reading = block.get('reading')
        if reading and block['status'] not in {'finished', 'expired'}:
            result['title'] = reading['title']
            result['reading'] = {k: reading[k] for k in ('title', 'passage', 'source', 'level')}
        if block['status'] not in {'finished', 'expired'} and block['phase'] not in {'complete', 'reading'}:
            bp = self.blueprint(block)
            result['task'] = learner_payload(bp)
            if not result['task'].get('responseKeys'):
                result['task']['responseKeys'] = ['answer']
            if bp['skill'] == 'listening':
                result['task']['audioText'] = bp['content'].get('serverOnly', {}).get('generatedAudioText') or bp['content'].get('stimulus')
            if bp['skill'] == 'speaking':
                result['task']['tutorPrompt'] = bp['content'].get('serverOnly', {}).get('generatedAudioText') or ' '.join(bp['content'].get('tutorPrompts', []))
            result['opportunityId'] = f'{block["id"]}:{block["cursor"]}'
            teaching = None
            if bp['content']['id'] in TEACHING:
                title, explanation, example = TEACHING[bp['content']['id']]
                if reading:
                    explanation = 'Look at this part of the passage.'
                    example = bp['content']['serverOnly']['evidence']
                teaching = {'title': title, 'explanation': explanation, 'example': example}
            result['teaching'] = teaching if block['phase'] == 'teaching' or block.get('assisted') else None
            result['assisted'] = block.get('assisted', False)
        return result

    def blueprint(self, block):
        bid = block['blueprintIds'][block['cursor']]
        if block.get('reading'):
            return block['reading']['blueprints'][bid]
        if block.get('generatedBlueprints'):
            return block['generatedBlueprints'][bid]
        return self.bps[bid]

    def introduce_targets(self, tx, bp):
        for rule in bp['targetRubrics']:
            key = identity(rule['targetId'], rule['facet'], bp['skill'])
            if not tx.get('targets', key):
                tx.put('targets', key, {'id': key, 'ownerId': self.owner_id, 'targetId': rule['targetId'],
                    'facet': rule['facet'], 'skill': bp['skill'], 'introducedAt': self.now().isoformat(),
                    'review': introduced(self.now()), 'state': 'introduced', 'evidence': []})


    def current(self, tx):
        profile = tx.get('profiles', self.owner_id) or {}
        bid = profile.get('currentBlockId')
        block = tx.get('blocks', bid) if bid else None
        if block and block['status'] in {'active', 'paused'} and block['phase'] != 'complete' and block['curriculumVersion'] == self.course['version']:
            return block
        return None

    def pick(self, tx, count=3):
        attempts = tx.all('attempts')
        practiced = {a['blueprintId'] for a in attempts}
        states = {r['id']: r for r in tx.all('targets')}
        now = self.now()
        ordered_due = []
        for bp in self.pool:
            due = [states.get(identity(r['targetId'], r['facet'], bp['skill'])) for r in bp['targetRubrics']]
            dates = [s['review']['dueAt'] for s in due if s and s.get('review') and datetime.fromisoformat(s['review']['dueAt']) <= now]
            if dates:
                ordered_due.append((min(dates), bp['id']))
        due_ids = [bid for _, bid in sorted(ordered_due)]
        new_ids = [b['id'] for b in self.pool if b['id'] not in practiced]
        recent = {a['blueprintId']: a['createdAt'] for a in reversed(attempts)}
        consolidation = sorted([b['id'] for b in self.pool], key=lambda bid: recent.get(bid, ''))
        profile = tx.get('profiles', self.owner_id) or {}
        slot = profile.get('completedTasks', 0)
        selected = []
        for i in range(count):
            choices = (due_ids, new_ids) if (slot+i) % 3 != 2 else (new_ids, due_ids)
            chosen = next((bid for pool in (*choices, consolidation) for bid in pool if bid not in selected), None)
            if chosen:
                selected.append(chosen)
        reason = 'A gentle review of familiar language.' if selected and selected[0] in due_ids else 'A small next step in everyday introductions.' if new_ids else 'Revisit familiar language. Repetition is practice, not a test.'
        return selected, reason

    def pick_skill(self, tx, skill, count, topic_id=None):
        if skill == 'writing':
            count = 1
        full_pool = self.skill_pools[skill]
        pool = full_pool
        if topic_id:
            topic = next((item for item in self.inventory['topics'] if item['id'] == topic_id), None)
            if not topic:
                raise AppError('NOT_FOUND', 'This topic could not be found.', 404)
            targets = set(topic.get('targetIds', []))
            generated = [bp for bp in self.bps.values()
                         if bp['id'].startswith(f"a1-generated-{topic_id}-{skill}-")]
            if generated:
                pool = generated
            else:
                scoped = [bp for bp in pool if any(rule['targetId'] in targets for rule in bp['targetRubrics'])]
                if scoped:
                    pool = scoped
        profile = tx.get('profiles', self.owner_id) or {}
        attempts = tx.all('attempts')
        practiced = {attempt['blueprintId'] for attempt in attempts}
        states = {record['id']: record for record in tx.all('targets')}
        now = self.now()
        due = []
        for bp in pool:
            dates = []
            for rule in bp['targetRubrics']:
                state = states.get(identity(rule['targetId'], rule['facet'], bp['skill']))
                if state and state.get('review') and datetime.fromisoformat(state['review']['dueAt']) <= now:
                    dates.append(state['review']['dueAt'])
            if dates:
                due.append((min(dates), bp['id']))
        due_ids = [bid for _, bid in sorted(due)]
        new_ids = [bp['id'] for bp in pool if bp['id'] not in practiced]
        recent = {attempt['blueprintId']: attempt['createdAt'] for attempt in reversed(attempts)}
        consolidation = sorted((bp['id'] for bp in pool), key=lambda bid: recent.get(bid, ''))
        selected = []
        # Maintenance is a lightweight context list: it contributes at most
        # two mixed questions and never creates a new mastery obligation.
        topics = {topic['id']: topic for topic in self.inventory['topics']}
        maintenance_ids = []
        for topic_id in profile.get('maintenanceTopics', []):
            topic = topics.get(topic_id)
            if not topic:
                continue
            targets = set(topic.get('targetIds', []))
            maintenance_ids.extend(bp['id'] for bp in pool
                                   if any(rule['targetId'] in targets for rule in bp['targetRubrics']))
        for candidate in maintenance_ids[:2]:
            if candidate not in selected:
                selected.append(candidate)
                if len(selected) == count:
                    break
        for candidates in (due_ids, new_ids, consolidation):
            for candidate in candidates:
                if candidate not in selected:
                    selected.append(candidate)
                if len(selected) == count:
                    break
            if len(selected) == count:
                break
        # A topic can legitimately have only one authored speaking exercise.
        # Do not fill the whole set by repeating that same prompt: continue
        # with unused exercises from the full skill pool, then repeat only if
        # the curriculum genuinely has no more distinct exercises.
        if len(selected) < count:
            for candidate in (bp['id'] for bp in full_pool):
                if candidate not in selected:
                    selected.append(candidate)
                if len(selected) == count:
                    break
        if selected and len(selected) < count:
            for index in range(count - len(selected)):
                selected.append(selected[index % len(selected)])
        reason = ('A due review comes first.' if selected and selected[0] in due_ids else
                  'A small next step in this skill.' if new_ids else
                  'Revisit familiar material to strengthen recall.')
        return selected, reason

    def topic_reading_blueprints(self, topic):
        targets = set(topic.get('targetIds', []))
        generated = [blueprint for blueprint in self.bps.values()
                     if blueprint['id'].startswith(f"a1-generated-{topic['id']}-reading-")]
        if len(generated) >= 10:
            return generated[:10]
        matched = [blueprint for blueprint in self.pool
                   if any(rule['targetId'] in targets for rule in blueprint['targetRubrics'])]
        # A few introductory topics use a curriculum alias (for example
        # “greeting” versus the authored farewell target). Do not strand the
        # learner behind a perpetual “being prepared” screen: prioritize any
        # matching exercises, then complete a normal ten-question reading set.
        ordered = matched + [blueprint for blueprint in self.pool if blueprint not in matched]
        return ordered[:10]

    @staticmethod
    def generated_exercise_type(context):
        return 'topic-specific' if (context or {}).get('mode') == 'topic' else 'generalized'

    def reading_generated_exercises(self, content_id, reading, now):
        context = reading.get('context', {})
        questions, correct_answers = [], []
        for blueprint_id, blueprint in reading['blueprints'].items():
            question = blueprint['content']['questions'][0]
            server_only = blueprint['content'].get('serverOnly', {})
            questions.append({'questionId': blueprint_id, 'prompt': question['prompt']})
            correct_answers.append({'questionId': blueprint_id,
                'answers': list(server_only.get('acceptedAnswers', [])),
                'evidence': server_only.get('evidence')})
        return [{
            'exerciseId': content_id,
            'exerciseType': self.generated_exercise_type(context),
            'generatedAt': now.isoformat(),
            'promptVersion': 'reading-v2',
            'questions': questions,
            'correctAnswers': correct_answers,
            'userAnswers': [],
            'evaluationResults': [],
        }]

    def listening_generated_exercises(self, content_id, generated, now):
        context = generated.get('context', {})
        exercises = []
        for blueprint in generated['blueprints']:
            blueprint_id = blueprint['id']
            question = blueprint['content']['questions'][0]
            question_id = f'{content_id}:{blueprint_id}'
            exercises.append({
                'exerciseId': question_id,
                'exerciseType': self.generated_exercise_type(context),
                'generatedAt': now.isoformat(),
                'promptVersion': 'practice-v1',
                'questions': [{'questionId': blueprint_id, 'prompt': question['prompt']}],
                'correctAnswers': [{'questionId': blueprint_id,
                    'answers': list(question.get('acceptedAnswers', []))}],
                'userAnswers': [],
                'evaluationResults': [],
            })
        return exercises

    def save_generated_result(self, block, blueprint, answers, rows, now, feedback=None):
        content = block.get('generatedContent')
        if not content:
            return
        exercises = content.get('exercises', [])
        question_id = blueprint['id']
        exercise = next((item for item in exercises
                         if any(question.get('questionId') == question_id for question in item.get('questions', []))), None)
        if not exercise:
            return
        exercise.setdefault('userAnswers', []).append({
            'questionId': question_id, 'answers': dict(answers), 'submittedAt': now.isoformat()})
        result = {'questionId': question_id, 'outcomes': [dict(row) for row in rows],
                  'evaluatedAt': now.isoformat()}
        if feedback:
            result['feedback'] = feedback
        exercise.setdefault('evaluationResults', []).append(result)

    def new_block(self, tx, session_id=None, reading=None):
        ids, reason = self.pick(tx)
        now, bid = self.now(), str(uuid4())
        block = {'id': bid, 'ownerId': self.owner_id, 'sessionId': session_id or str(uuid4()),
            'curriculumVersion': self.course['version'], 'blueprintIds': ids, 'cursor': 0,
            'version': 1, 'status': 'active', 'phase': 'teaching', 'draft': '', 'assisted': False,
            'reason': reason, 'createdAt': now.isoformat(), 'expiresAt': (now+timedelta(hours=24)).isoformat()}
        if reading:
            block.update(reading=reading, kind='generated-reading', phase='reading', blueprintIds=list(reading['blueprints']))
            if reading.get('topicId'):
                block['topicId'] = reading['topicId']
            context = reading.get('context', {})
            content_id = str(uuid4())
            block['generatedContentId'] = content_id
            block['generatedContent'] = {
                'id': content_id, 'kind': 'reading-passage', 'skill': 'reading',
                'topicId': reading.get('topicId') or context.get('topicId'),
                'topicTitle': context.get('topicTitle'), 'level': reading.get('level', context.get('level', 'A1')),
                'title': reading['title'], 'passage': reading['passage'], 'createdAt': now.isoformat(),
                'exercises': self.reading_generated_exercises(content_id, reading, now)}
        tx.put('blocks', bid, block)
        profile = tx.get('profiles', self.owner_id) or {'ownerId': self.owner_id, 'completedTasks': 0}
        profile['currentBlockId'] = bid
        tx.put('profiles', self.owner_id, profile)
        return block

    def new_skill_block(self, tx, skill, topic_id=None, generated=None):
        # A normal lesson is a meaningful practice set. The UI can still use
        # “Make lesson shorter” to trim it to three items when needed.
        count = 10
        ids, reason = self.pick_skill(tx, skill, count, topic_id=topic_id)
        if generated:
            generated_bps = generated['blueprints']
            ids = [bp['id'] for bp in generated_bps]
            if skill == 'writing':
                ids = ids[:1]
        if not ids:
            raise AppError('PRACTICE_NOT_READY', 'This practice section has no exercises yet.')
        now, bid = self.now(), str(uuid4())
        block = {'id': bid, 'ownerId': self.owner_id, 'sessionId': str(uuid4()),
            'curriculumVersion': self.course['version'], 'blueprintIds': ids, 'cursor': 0,
            'version': 1, 'status': 'active', 'phase': 'answering', 'draft': '', 'assisted': False,
            'reason': reason, 'kind': 'skill-practice', 'skill': skill,
            'createdAt': now.isoformat(), 'expiresAt': (now + timedelta(hours=24)).isoformat()}
        if generated:
            block['generatedBlueprints'] = {bp['id']: bp for bp in generated['blueprints']}
            block['generatedTitle'] = generated['title']
            block['practiceLevel'] = generated['level']
            if skill == 'listening':
                content_id = str(uuid4())
                context = generated.get('context', {})
                block['generatedContentId'] = content_id
                block['generatedContent'] = {
                    'id': content_id, 'kind': 'listening-transcripts', 'skill': skill,
                    'topicId': topic_id or context.get('topicId'), 'topicTitle': context.get('topicTitle'),
                    'level': generated['level'], 'title': generated['title'],
                    'transcripts': [{'blueprintId': bp['id'], 'transcript': bp['content']['serverOnly']['generatedAudioText']}
                                    for bp in generated['blueprints']], 'createdAt': now.isoformat(),
                    'exercises': self.listening_generated_exercises(content_id, generated, now)}
        if topic_id:
            block['topicId'] = topic_id
        if skill == 'listening' and not generated:
            raise AppError('PRACTICE_GENERATION_FAILED', 'Generated listening content is required.')
        self.introduce_targets(tx, self.blueprint(block))
        tx.put('blocks', bid, block)
        profile = tx.get('profiles', self.owner_id) or {'ownerId': self.owner_id, 'completedTasks': 0}
        profile['currentBlockId'] = bid
        tx.put('profiles', self.owner_id, profile)
        return block

    def new_mastery_test(self, tx, topic_id):
        topic = next((item for item in self.inventory['topics'] if item['id'] == topic_id), None)
        if not topic:
            raise AppError('NOT_FOUND', 'This topic could not be found.', 404)
        targets = set(topic.get('targetIds', []))
        topic_key = ''.join(character for character in topic.get('label', '').lower() if character.isalnum())
        topic_aliases = {topic_key, topic_key.removesuffix('s'), topic_key.removesuffix('ings')}
        selected = []
        matched_skills = set()
        for skill in ('reading', 'listening', 'writing', 'speaking'):
            pool = self.pool if skill == 'reading' else self.skill_pools[skill]
            matches = [bp for bp in pool if any(rule['targetId'] in targets for rule in bp['targetRubrics'])]
            if not matches:
                matches = [bp for bp in pool if any(alias and alias in ''.join(character for character in bp['id'].lower() if character.isalnum()) for alias in topic_aliases)]
            # A mastery check must always be available for an introduced
            # topic. When authored target coverage is incomplete, use the
            # closest general exercises for that skill rather than blocking
            # the learner with a readiness error.
            if not matches:
                matches = list(pool)
            if matches:
                matched_skills.add(skill)
            # A topic may have only one directly tagged exercise.  Keep the
            # mastery check substantial by filling the remaining slots from
            # the same skill pool instead of silently shrinking to one item.
            chosen = list(matches[:3])
            chosen_ids = {bp['id'] for bp in chosen}
            chosen.extend(bp for bp in pool if bp['id'] not in chosen_ids and len(chosen) < 3)
            selected.extend(bp['id'] for bp in chosen)
        if matched_skills != {'reading', 'listening', 'writing', 'speaking'}:
            raise AppError('PRACTICE_NOT_READY', 'This mastery test is not ready yet.')
        bid = str(uuid4()); now = self.now()
        block = {'id': bid, 'ownerId': self.owner_id, 'sessionId': str(uuid4()),
            'curriculumVersion': self.course['version'], 'blueprintIds': selected, 'cursor': 0,
            'version': 1, 'status': 'active', 'phase': 'answering', 'draft': '', 'assisted': False,
            'reason': 'A four-skill mastery check for this topic.', 'kind': 'mastery-test',
            'skill': 'reading', 'topicId': topic_id, 'createdAt': now.isoformat(),
            'expiresAt': (now + timedelta(hours=24)).isoformat()}
        self.introduce_targets(tx, self.blueprint(block))
        tx.put('blocks', bid, block)
        profile = tx.get('profiles', self.owner_id) or {'ownerId': self.owner_id, 'completedTasks': 0}
        profile['currentBlockId'] = bid; tx.put('profiles', self.owner_id, profile)
        return block

    def plan_skill(self, skill, body):
        if skill not in self.skill_pools:
            raise AppError('NOT_FOUND', 'This practice section is not available.', 404)
        payload = dict(body, skill=skill)
        return self.mutate('plan-skill', payload)

    def mutate(self, operation, body, bid=None):
        generated = operation in {'plan-reading', 'plan-skill'}
        requested_topic_id = body.get('topicId')
        if operation == 'continue':
            with self.store.transaction() as tx:
                previous_block = self.get_block(tx, bid)
                generated = previous_block.get('kind') == 'generated-reading'
                requested_topic_id = previous_block.get('topicId')
        if operation == 'plan-skill':
            if not self.generation_lock.acquire(blocking=False):
                raise AppError('PRACTICE_GENERATION_BUSY', 'Another practice set is being prepared. Please try again shortly.')
            try:
                with self.store.transaction() as tx:
                    self.cleanup(tx)
                    current = self.current(tx)
                    if (current and not body.get('regenerate') and current.get('kind') == 'skill-practice'
                            and current.get('skill') == body['skill'] and current.get('topicId') == requested_topic_id):
                        return self.public_block(current)
                    ids, _ = self.pick_skill(tx, body['skill'], 1 if body['skill'] == 'writing' else 10,
                                             topic_id=requested_topic_id)
                    if not ids:
                        raise AppError('PRACTICE_NOT_READY', 'No exercises are available for this practice set.')
                    context = {'mode': 'topic' if requested_topic_id else 'general', 'level': body.get('level', 'A1'),
                               'topicTitle': 'Everyday German', 'variantSeed': body['requestId']}
                    if requested_topic_id:
                        topic, _ = self.introduction_topic(requested_topic_id)
                        context.update(level=topic['level'], topicId=topic['id'], topicTitle=topic['label'])
                blueprints = [self.bps[exercise_id] for exercise_id in ids]
                practice = self.practice_generator(blueprints, body['skill'], context)
                return self._mutate(operation, body, bid, practice=practice)
            except PracticeGenerationUnavailable as error:
                raise AppError('PRACTICE_GENERATION_FAILED', str(error), 503) from None
            finally:
                self.generation_lock.release()
        if not generated:
            if operation == 'submit' and bid:
                payload_hash = self.request_hash(operation, body, bid)
                with self.store.transaction() as tx:
                    previous = tx.get('requests', body['requestId'])
                    if previous:
                        if previous['payloadHash'] != payload_hash:
                            raise AppError('REQUEST_CONFLICT', 'This request was already used for a different change.')
                        return self.public_block(self.get_block(tx, previous['blockId']))
                    candidate = self.get_block(tx, bid)
                    bp = self.blueprint(candidate)
                    needs_assessment = bp['assessment'] == 'model'
                    is_mastery = candidate.get('kind') == 'mastery-test'
                    mastery_final = is_mastery and candidate['cursor'] + 1 == len(candidate['blueprintIds'])
                if needs_assessment:
                    if (candidate['version'] != body.get('expectedVersion') or candidate['phase'] != 'answering'
                            or body.get('opportunityId') != f'{candidate["id"]}:{candidate["cursor"]}'):
                        raise AppError('VERSION_CONFLICT', 'This activity changed. Reload it before submitting.')
                    if not self.generation_lock.acquire(blocking=False):
                        raise AppError('ASSESSMENT_BUSY', 'Your answer is being checked. Try again shortly.')
                    try:
                        answer = body.get('answers', {}).get('answer', '')
                        if bp['skill'] == 'speaking' and body.get('audioBase64'):
                            audio_assessment = self.audio_assessment_generator(
                                bp, body['audioBase64'], body.get('audioMimeType', ''))
                            if is_mastery:
                                if mastery_final:
                                    return self._mutate(operation, body, bid,
                                                        mastery_assessments=self._mastery_batch_assessments(
                                                            candidate, body, audio_assessment))
                                return self._mutate(operation, body, bid,
                                                    mastery_collect=True,
                                                    mastery_audio_assessment=audio_assessment)
                            assessment = audio_assessment
                        else:
                            if is_mastery and not mastery_final:
                                return self._mutate(operation, body, bid, mastery_collect=True)
                            if is_mastery and mastery_final:
                                return self._mutate(operation, body, bid,
                                                    mastery_assessments=self._mastery_batch_assessments(candidate, body))
                            assessment = self.assessment_generator(bp, answer)
                        return self._mutate(operation, body, bid, model_assessment=assessment)
                    except AssessmentUnavailable as error:
                        raise AppError('ASSESSMENT_UNAVAILABLE', str(error), 503) from None
                    finally:
                        self.generation_lock.release()
            if operation == 'submit' and bid:
                with self.store.transaction() as tx:
                    candidate = self.get_block(tx, bid)
                if candidate.get('kind') == 'mastery-test':
                    if candidate['phase'] != 'answering' or candidate['cursor'] + 1 >= len(candidate['blueprintIds']):
                        # The final deterministic item is committed together
                        # with any deferred model assessments below.
                        return self._mutate(operation, body, bid,
                                            mastery_assessments=self._mastery_batch_assessments(candidate, body))
                    return self._mutate(operation, body, bid, mastery_collect=True)
            return self._mutate(operation, body, bid)
        # Only one generation in flight for this local learner. Network I/O is
        # outside the database transaction so reads and saves stay responsive.
        if not self.generation_lock.acquire(blocking=False):
            raise AppError('READING_BUSY', 'A passage is being prepared. Try again shortly.')
        try:
            payload_hash = self.request_hash(operation, body, bid)
            with self.store.transaction() as tx:
                self.cleanup(tx)
                previous = tx.get('requests', body['requestId'])
                if previous:
                    if previous['payloadHash'] != payload_hash:
                        raise AppError('REQUEST_CONFLICT', 'This request was already used for a different change.')
                    return self.public_block(self.get_block(tx, previous['blockId']))
                current = self.current(tx)
                if (operation == 'plan-reading' and current and not body.get('regenerate') and current.get('kind') == 'generated-reading'
                        and current.get('topicId') == requested_topic_id):
                    needs_generation = False
                else:
                    needs_generation = True
                if operation == 'continue':
                    old = self.get_block(tx, bid)
                    final_feedback = old['phase'] == 'feedback' and old['cursor'] + 1 == len(old['blueprintIds'])
                    if old['version'] != body['expectedVersion'] or old['status'] in {'expired', 'finished'} or (old['phase'] != 'complete' and not final_feedback):
                        raise AppError('INVALID_STEP', 'Reload this lesson before continuing.')
                if requested_topic_id:
                    topic, _ = self.introduction_topic(requested_topic_id)
                    topic_blueprints = self.topic_reading_blueprints(topic)
                    if not topic_blueprints:
                        raise AppError('PRACTICE_NOT_READY', 'Practice exercises for this topic are still being prepared.')
                    ids = [blueprint['id'] for blueprint in topic_blueprints]
                else:
                    ids, _ = self.pick(tx, count=5)
            context = {'mode': 'topic' if requested_topic_id else 'general', 'level': body.get('level', 'A1'),
                       'topicTitle': 'Everyday introductions', 'variantSeed': body['requestId']}
            if requested_topic_id:
                topic, _ = self.introduction_topic(requested_topic_id)
                context.update(level=topic['level'], topicId=topic['id'], topicTitle=topic['label'])
            reading = self.call_reading_generator([self.bps[i] for i in ids], context) if needs_generation else None
            if reading is not None and requested_topic_id:
                reading['topicId'] = requested_topic_id
            return self._mutate(operation, body, bid, reading)
        except ReadingUnavailable as error:
            raise AppError('READING_UNAVAILABLE', str(error), 503) from None
        finally:
            self.generation_lock.release()

    def call_reading_generator(self, blueprints, context):
        """Keep injected/local generators compatible while the live adapter accepts context."""
        callable_target = getattr(self.reading_generator, 'side_effect', None) or self.reading_generator
        try:
            parameters = inspect.signature(callable_target).parameters.values()
            positional = [parameter for parameter in parameters
                          if parameter.kind in {parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD}]
            variadic = any(parameter.kind == parameter.VAR_POSITIONAL for parameter in parameters)
        except (TypeError, ValueError):
            positional, variadic = [None, None], False
        if not variadic and len(positional) <= 1:
            return self.reading_generator(blueprints)
        return self.reading_generator(blueprints, context)

    @staticmethod
    def request_hash(operation, body, bid):
        return hashlib.sha256(json.dumps({'operation': operation, 'block': bid, 'body': body}, sort_keys=True).encode()).hexdigest()

    @staticmethod
    def _mastery_response(bp, body, assessment=None):
        answers = dict(body.get('answers') or {})
        return {'blueprintId': bp['id'], 'answers': answers,
                'audio': bool(body.get('audioBase64')), 'assessment': assessment}

    def _mastery_batch_assessments(self, block, body, current_audio_assessment=None):
        """Build the final mastery assessment map without touching storage."""
        responses = list(block.get('masteryAnswers', []))
        bp = self.blueprint(block)
        responses.append(self._mastery_response(bp, body, current_audio_assessment))
        text_items, assessments = [], {}
        for response in responses:
            exercise = self.bps[response['blueprintId']]
            if response.get('assessment'):
                assessments[exercise['id']] = response['assessment']
            elif exercise['assessment'] == 'model':
                answer = response.get('answers', {}).get('answer', '')
                text_items.append({'blueprint': exercise, 'answer': answer})
        if text_items:
            assessments.update(self.mastery_assessment_generator(text_items))
        return assessments

    def _mutate(self, operation, body, bid=None, reading=None, model_assessment=None, practice=None,
                mastery_collect=False, mastery_audio_assessment=None, mastery_assessments=None):
        request_id = body['requestId']
        payload_hash = self.request_hash(operation, body, bid)
        with self.store.transaction() as tx:
            self.cleanup(tx)
            previous = tx.get('requests', request_id)
            if previous:
                if previous['payloadHash'] != payload_hash:
                    raise AppError('REQUEST_CONFLICT', 'This request was already used for a different change.')
                return self.public_block(self.get_block(tx, previous['blockId']))
            if operation in {'plan', 'plan-reading', 'plan-skill', 'plan-mastery'}:
                block = self.current(tx)
                if operation == 'plan-skill' and block and (body.get('regenerate') or block.get('kind') != 'skill-practice' or block.get('skill') != body['skill']):
                    block.update(status='paused', version=block['version'] + 1)
                    tx.put('blocks', block['id'], block)
                    block = None
                if (operation == 'plan-reading' and block
                        and (body.get('regenerate') or block.get('kind') != 'generated-reading' or block.get('topicId') != body.get('topicId'))):
                    # Preserve the old practice record and any saved draft.
                    block.update(status='paused', version=block['version']+1)
                    tx.put('blocks', block['id'], block)
                    block = None
                if not block:
                    block = self.new_mastery_test(tx, body['topicId']) if operation == 'plan-mastery' else self.new_skill_block(tx, body['skill'], body.get('topicId'), generated=practice) if operation == 'plan-skill' else self.new_block(tx, reading=reading)
                if block['status'] == 'paused':
                    block.update(status='active', version=block['version']+1)
            else:
                block = self.get_block(tx, bid)
                if block['status'] in {'expired', 'finished'}:
                    raise AppError('LESSON_CLOSED', 'This lesson has ended. Your saved practice is safe; start another small lesson.')
                if block['version'] != body['expectedVersion']:
                    raise AppError('VERSION_CONFLICT', 'This lesson changed in another tab. Reload the saved lesson before continuing.')
                if operation == 'resume':
                    if block['status'] != 'paused':
                        raise AppError('INVALID_STEP', 'This lesson is not waiting to be resumed.')
                    current = self.current(tx)
                    if current and current['id'] != block['id']:
                        current.update(status='paused', version=current['version'] + 1)
                        tx.put('blocks', current['id'], current)
                    block['status'] = 'active'
                    profile = tx.get('profiles', self.owner_id) or {'ownerId': self.owner_id, 'completedTasks': 0}
                    profile['currentBlockId'] = block['id']
                    tx.put('profiles', self.owner_id, profile)
                elif operation == 'continue':
                    if block['phase'] == 'feedback' and block['cursor'] + 1 == len(block['blueprintIds']):
                        block['phase'] = 'complete'
                    if block['phase'] != 'complete' or block.get('continuedTo'):
                        raise AppError('NOT_COMPLETE', 'Finish this small block before continuing.')
                    next_block = (self.new_skill_block(tx, block['skill']) if block.get('kind') == 'skill-practice'
                                  else self.new_block(tx, block['sessionId'], reading=reading))
                    block.update(continuedTo=next_block['id'], status='finished', draft='', version=block['version']+1)
                    block.pop('reading', None)
                    block['feedback'] = None
                    tx.put('blocks', block['id'], block)
                    block = next_block
                elif operation == 'finish':
                    block['status'] = 'finished' if block['phase'] == 'complete' else 'paused'
                    block['draft'] = '' if block['phase'] == 'complete' else body.get('draft', '')
                    if block['status'] == 'finished':
                        block.pop('reading', None)
                        block['feedback'] = None
                elif operation == 'pause':
                    block.update(status='paused', draft=body.get('draft', '') if block['phase'] == 'answering' else '')
                elif operation == 'advance':
                    if block['phase'] in {'teaching', 'reading'}:
                        self.introduce_targets(tx, self.blueprint(block))
                        block.update(phase='answering', status='active')
                    elif block['phase'] == 'feedback':
                        block['cursor'] += 1
                        block.update(phase='complete' if block['cursor'] == len(block['blueprintIds']) else 'answering' if block.get('reading') or block.get('kind') in {'skill-practice', 'mastery-test'} else 'teaching',
                                     feedback=None, draft='', assisted=False)
                        if block['phase'] == 'answering':
                            self.introduce_targets(tx, self.blueprint(block))
                    else:
                        raise AppError('INVALID_STEP', 'Answer this question before moving on.')
                elif operation == 'smaller':
                    if block['phase'] not in {'reading', 'teaching', 'answering', 'feedback'}:
                        raise AppError('INVALID_STEP', 'This block is already complete.')
                    # Keep the shortened lesson predictable: one question
                    # total, while preserving the current question if the
                    # learner already started the set.
                    block['blueprintIds'] = block['blueprintIds'][:max(1, block['cursor'] + 1)]
                elif operation == 'hint':
                    if block['phase'] != 'answering':
                        raise AppError('INVALID_STEP', 'Hints are available while answering.')
                    block['assisted'] = True
                elif operation == 'submit':
                    if block.get('kind') == 'mastery-test':
                        self.submit_mastery(tx, block, body, mastery_collect,
                                            mastery_audio_assessment, mastery_assessments or {})
                    else:
                        self.submit(tx, block, body, model_assessment)
                else:
                    raise AppError('UNKNOWN_ACTION', 'This action is not available.', 404)
                block['version'] += 1
            block['expiresAt'] = (self.now()+timedelta(hours=24)).isoformat()
            self.update_topic_progress(tx, block)
            tx.put('blocks', block['id'], block)
            tx.put('requests', request_id, {'ownerId': self.owner_id, 'payloadHash': payload_hash, 'blockId': block['id']})
            return self.public_block(block)

    def submit_mastery(self, tx, block, body, collect, audio_assessment, assessments):
        if block['phase'] != 'answering' or body.get('opportunityId') != f'{block["id"]}:{block["cursor"]}':
            raise AppError('ALREADY_ANSWERED', 'This question is no longer waiting for an answer.')
        bp = self.blueprint(block)
        answers = body.get('answers') or {}
        if not any(value.strip() for value in answers.values()) and not body.get('audioBase64'):
            raise AppError('EMPTY_ANSWER', 'Write a short answer, or pause here.', 422)
        response = self._mastery_response(bp, body, audio_assessment)
        final = block['cursor'] + 1 == len(block['blueprintIds'])
        if collect and not final:
            block.setdefault('masteryAnswers', []).append(response)
            block['cursor'] += 1
            block.update(phase='answering', feedback=None, draft='', assisted=False)
            self.introduce_targets(tx, self.blueprint(block))
            return
        if not final:
            raise AppError('ASSESSMENT_REQUIRED', 'This mastery answer still needs to be assessed. Try again.', 503)

        responses = list(block.get('masteryAnswers', [])) + [response]
        if len(responses) != len(block['blueprintIds']):
            raise AppError('MASTERY_INCOMPLETE', 'The mastery test is incomplete. Reload it and try again.', 409)
        for item in responses:
            exercise = self.bps[item['blueprintId']]
            item_assessment = item.get('assessment') or assessments.get(exercise['id'])
            if exercise['assessment'] == 'model' and not item_assessment:
                raise AppError('ASSESSMENT_REQUIRED', 'The mastery test still needs assessment. Try again.', 503)
            rows = (item_assessment['observations'] if item_assessment else
                    grade_fixed(exercise, item['answers'], assisted=False))
            self.record_attempt(tx, block, exercise, item['answers'], rows, item_assessment)
        block.pop('masteryAnswers', None)
        block.update(cursor=len(block['blueprintIds']) - 1, phase='complete', feedback=None, draft='', assisted=False)

    def record_attempt(self, tx, block, bp, answers, rows, model_assessment=None):
        """Persist one mastery or regular attempt using the same ledger shape."""
        now = self.now()
        attempt_id = f'{block["id"]}:{block["blueprintIds"].index(bp["id"])}'
        events = []
        for row in rows:
            key = identity(row['targetId'], row['facet'], row['skill'])
            state = tx.get('targets', key)
            if not state:
                state = {'id': key, 'ownerId': self.owner_id, 'targetId': row['targetId'],
                         'facet': row['facet'], 'skill': row['skill'],
                         'introducedAt': now.isoformat(), 'review': introduced(now),
                         'state': 'introduced', 'evidence': []}
            observation = dict(row, attemptId=attempt_id, createdAt=now.isoformat(), studyDay=study_day(now),
                               variantFamilyId=bp['variantFamilyId'], rubricVersion='1')
            state['review'], reason = schedule(state['review'], row['outcome'], row['assisted'], now)
            observation['reviewApplied'] = reason == 'applied'
            if row['outcome'] not in {'uncertain', 'notObserved'}:
                state['evidence'] = (state['evidence'] + [observation])[-100:]
                state['state'] = 'secure-for-now' if mastered_target(state) else 'practising'
            events.append({'targetKey': key, 'reason': reason})
            tx.put('targets', key, state)
        tx.put('attempts', attempt_id, {'id': attempt_id, 'ownerId': self.owner_id, 'blueprintId': bp['id'],
            'objectiveId': bp['objectiveId'], 'curriculumVersion': block['curriculumVersion'],
            'createdAt': now.isoformat(), 'observations': rows, 'reviewEvents': events,
            'assessmentKind': 'model' if bp['assessment'] == 'model' else 'deterministic',
            'lessonId': block['id'], 'generatedContentId': block.get('generatedContentId')})
        profile = tx.get('profiles', self.owner_id)
        profile['completedTasks'] += 1
        tx.put('profiles', self.owner_id, profile)

    def submit(self, tx, block, body, model_assessment=None):
        if block['phase'] != 'answering' or body.get('opportunityId') != f'{block["id"]}:{block["cursor"]}':
            raise AppError('ALREADY_ANSWERED', 'This question is no longer waiting for an answer.')
        bp = self.blueprint(block)
        answers = body['answers']
        if not any(v.strip() for v in answers.values()) and not body.get('audioBase64'):
            raise AppError('EMPTY_ANSWER', 'Write a short answer, or pause here.', 422)
        if bp['assessment'] == 'model':
            if not model_assessment:
                raise AppError('ASSESSMENT_REQUIRED', 'This answer still needs to be assessed. Try again.', 503)
            rows = model_assessment['observations']
        else:
            rows = grade_fixed(bp, answers, assisted=block['assisted'])
        now = self.now()
        attempt_id = f'{block["id"]}:{block["cursor"]}'
        events = []
        for row in rows:
            key = identity(row['targetId'], row['facet'], row['skill'])
            state = tx.get('targets', key)
            if not state:
                state = {'id': key, 'ownerId': self.owner_id, 'targetId': row['targetId'],
                         'facet': row['facet'], 'skill': row['skill'],
                         'introducedAt': now.isoformat(), 'review': introduced(now),
                         'state': 'introduced', 'evidence': []}
            observation = dict(row, attemptId=attempt_id, createdAt=now.isoformat(), studyDay=study_day(now),
                               variantFamilyId=bp['variantFamilyId'], rubricVersion='1')
            state['review'], reason = schedule(state['review'], row['outcome'], row['assisted'], now)
            observation['reviewApplied'] = reason == 'applied'
            if row['outcome'] not in {'uncertain', 'notObserved'}:
                state['evidence'] = (state['evidence'] + [observation])[-100:]
                state['state'] = 'secure-for-now' if mastered_target(state) else 'practising'
            events.append({'targetKey': key, 'reason': reason})
            tx.put('targets', key, state)
        self.save_generated_result(block, bp, answers, rows, now,
                                   model_assessment.get('feedback') if model_assessment else None)
        tx.put('attempts', attempt_id, {'id': attempt_id, 'ownerId': self.owner_id, 'blueprintId': bp['id'],
            'objectiveId': bp['objectiveId'], 'curriculumVersion': block['curriculumVersion'],
            'createdAt': now.isoformat(), 'observations': rows, 'reviewEvents': events,
            'assessmentKind': 'model' if bp['assessment'] == 'model' else 'deterministic',
            'lessonId': block['id'], 'generatedContentId': block.get('generatedContentId')})
        profile = tx.get('profiles', self.owner_id)
        profile['completedTasks'] += 1
        tx.put('profiles', self.owner_id, profile)
        correct = all(row['outcome'] == 'correct' for row in rows)
        answer = '' if bp['assessment'] == 'model' else bp['content']['questions'][0]['acceptedAnswers'][0]
        feedback_message = (model_assessment['feedback'] if bp['assessment'] == 'model' else
            'You found the right information.' if correct else
            'I couldn’t confidently match that answer. Here is one answer this exercise accepts.')
        block.update(phase='feedback', draft='', feedback={
            'tone': 'success' if correct else 'support',
            'title': 'You’ve got it.' if correct else 'Let’s look at it together.',
            'message': feedback_message,
            'example': answer, 'assisted': block['assisted'],
            'reviewNote': 'Saved as practice. Your next review time stays the same.' if all(e['reason'] != 'applied' for e in events) else 'Saved. This will return in a later review.'})
        # A mastery check is a single atomic assessment.  Do not leave its
        # final answer waiting for a second client-side /advance request:
        # that request could be lost while the learner is still looking at
        # the success feedback, leaving the test neither complete nor scored
        # in topic progress.
        if block.get('kind') == 'mastery-test' and block['cursor'] + 1 == len(block['blueprintIds']):
            block.update(phase='complete', feedback=None, draft='')

    def block(self, bid):
        with self.store.transaction() as tx:
            self.cleanup(tx)
            return self.public_block(self.get_block(tx, bid))

    def home(self):
        with self.store.transaction() as tx:
            self.cleanup(tx)
            current = self.current(tx)
            states = tx.all('targets')
            count = (tx.get('profiles', self.owner_id) or {}).get('completedTasks', 0)
            saved = [self.public_block(block) for block in tx.all('blocks')
                     if block['status'] == 'paused' and (not current or block['id'] != current['id'])
                     and block['curriculumVersion'] == self.course['version']][:4]
            return {'mode': 'firebase' if getattr(self.store, 'is_cloud', False) else 'local-preview', 'curriculumStatus': 'draft', 'syncConnected': bool(getattr(self.store, 'is_cloud', False)),
                'resume': self.public_block(current) if current else None, 'saved': saved,
                'practiced': count, 'introduced': len(states),
                'due': sum(bool(s.get('review')) and datetime.fromisoformat(s['review']['dueAt']) <= self.now() for s in states),
                'recommendation': {'title': 'Getting to know someone', 'description': 'Read a few everyday introductions. Find a name, a place, or a little shared language.',
                    'skill': 'Reading', 'level': 'A1 foundations', 'estimatedMinutes': 5}}

    def progress(self):
        with self.store.transaction() as tx:
            states = tx.all('targets')
            attempts = tx.all('attempts')
            rows = []
            for state in states:
                target = self.targets[state['targetId']]
                rows.append({'id': state['id'], 'label': target.get('label', target.get('title', state['targetId'])),
                    'facet': state['facet'], 'skill': state['skill'], 'state': state['state'],
                    'dueAt': state['review']['dueAt'] if state.get('review') else None})
            return {'targets': rows, 'skills': [{'skill': skill,
                'attempts': sum(any(o['skill'] == skill for o in a['observations']) for a in attempts),
                'state': 'practising' if any(s['skill'] == skill and s['state'] != 'introduced' for s in states) else 'not-yet-assessed'}
                for skill in ('reading', 'listening', 'writing', 'speaking')], 'cefrCertified': False}

    def introduction_topic(self, topic_id):
        topic = next((t for t in self.inventory['topics'] if t['id'] == topic_id), None)
        if not topic:
            raise AppError('NOT_FOUND', 'This topic could not be found.', 404)
        unit = next(u for u in self.course['units'] if u['id'] == topic['unitId'])
        return topic, unit

    def introduction_view(self, tx, topic, unit):
        lesson = tx.get('introLessons', topic['id'])
        chat = tx.get('introChats', topic['id'])
        topic_targets = set(topic.get('targetIds', []))
        topic_key = ''.join(character for character in topic.get('label', '').lower() if character.isalnum())
        topic_aliases = {topic_key, topic_key.removesuffix('s'), topic_key.removesuffix('ings')}
        progress = []
        # Vocabulary is a separate home practice area. Lesson progress and
        # lesson-scoped practice intentionally cover the four core skills only.
        progress_pools = {'reading': self.pool, **{skill: self.skill_pools[skill]
                          for skill in ('listening', 'writing', 'speaking')}}
        for skill, pool in progress_pools.items():
            # Topic practice may use generated blueprints that are stored in
            # self.bps but are intentionally not part of the authored pool.
            # Include them when deriving the topic's skill meter, otherwise
            # valid generated listening evidence is invisible to progress.
            generated_pool = [bp for bp in self.bps.values()
                              if bp['id'].startswith(f'a1-generated-{topic["id"]}-{skill}-')]
            pool = list(pool) + generated_pool
            relevant = [rule for bp in pool for rule in bp['targetRubrics']
                        if rule['targetId'] in topic_targets or any(alias and alias in ''.join(character for character in bp['id'].lower() if character.isalnum()) for alias in topic_aliases)]
            keys = {identity(rule['targetId'], rule['facet'], skill) for rule in relevant}
            states = [tx.get('targets', key) for key in keys]
            mastered = sum(bool(state and state.get('state') == 'secure-for-now') for state in states)
            stored = tx.get('topicProgress', topic['id']) or {}
            test_score = stored.get('testScores', {}).get(skill)
            evidence_progress = sum(min(1, len(state.get('evidence', [])) / 5) for state in states if state) if states else 0
            percent = round(evidence_progress / len(states) * 100) if states else 0
            if test_score is not None:
                percent = max(percent, round(float(test_score) * 100))
            test_mastered = test_score is not None and float(test_score) > 0.8
            progress.append({'skill': skill, 'label': 'Vocabulary' if skill == 'vocabulary' else skill.title(),
                             'state': 'mastered' if test_mastered or (states and mastered == len(states)) else
                             'in-progress' if any(state and state.get('state') != 'introduced' for state in states) else 'not-started',
                             'percent': percent})
        required_skills = list(dict.fromkeys(['reading', *topic.get('requiredSkills', [])]))
        return {'topicId': topic['id'], 'title': topic['label'], 'level': topic['level'], 'unitTitle': unit['title'],
                'completed': bool(tx.get('topicIntroductions', topic['id'])),
                'practiceSkills': [skill for skill in required_skills
                                   if skill != 'vocabulary' and (skill == 'reading' or skill in self.skill_pools)],
                'progress': progress,
                'lesson': {key: lesson[key] for key in ('id', 'introduction', 'usage', 'examples', 'notes')} if lesson else None,
                'messages': chat['messages'] if chat and lesson and chat['lessonId'] == lesson['id'] else []}

    def introduction(self, topic_id):
        topic, unit = self.introduction_topic(topic_id)
        with self.store.transaction() as tx:
            self.cleanup(tx)
            return self.introduction_view(tx, topic, unit)

    def prepare_introduction(self, topic_id, body):
        topic, unit = self.introduction_topic(topic_id)
        request_id = body['requestId']
        fingerprint = self.request_hash('intro-prepare', body, topic_id)
        if not self.generation_lock.acquire(blocking=False):
            raise AppError('GENERATION_BUSY', 'Another lesson is being prepared. Please try again shortly.')
        try:
            with self.store.transaction() as tx:
                self.cleanup(tx)
                previous = tx.get('introRequests', request_id)
                if previous and previous['payloadHash'] != fingerprint:
                    raise AppError('REQUEST_CONFLICT', 'This request was already used for a different change.')
                existing_lesson = tx.get('introLessons', topic_id)
                if existing_lesson and existing_lesson.get('promptVersion') == INTRO_PROMPT_VERSION:
                    tx.put('introRequests', request_id, {'payloadHash': fingerprint, 'topicId': topic_id})
                    return self.introduction_view(tx, topic, unit)
                if previous:
                    raise AppError('INTRO_EXPIRED', 'This introduction is unavailable. Open the topic again.')
            content = None
            if getattr(self.store, 'is_cloud', False):
                try:
                    content = self.store.shared_get('introductions', topic_id)
                except Exception:
                    content = None
            if content and content.get('topicId') == topic_id and content.get('promptVersion') == INTRO_PROMPT_VERSION:
                content = {key: content[key] for key in ('introduction', 'usage', 'examples', 'notes') if key in content}
            else:
                content = self.introduction_generator(topic, unit)
                if getattr(self.store, 'is_cloud', False):
                    try:
                        self.store.shared_put('introductions', topic_id, dict(content, topicId=topic_id,
                            curriculumVersion=self.course['version'], promptVersion=INTRO_PROMPT_VERSION))
                    except Exception:
                        # User progress must still succeed if the shared cache
                        # is temporarily unavailable.
                        pass
            now = self.now()
            lesson = dict(content, id=str(uuid4()), topicId=topic_id, ownerId=self.owner_id,
                          promptVersion=INTRO_PROMPT_VERSION,
                          createdAt=now.isoformat())
            with self.store.transaction() as tx:
                tx.put('introLessons', topic_id, lesson)
                tx.put('introRequests', request_id, {'payloadHash': fingerprint, 'topicId': topic_id})
                return self.introduction_view(tx, topic, unit)
        except IntroductionUnavailable as error:
            raise AppError('INTRO_UNAVAILABLE', str(error), 503) from None
        finally:
            self.generation_lock.release()

    def complete_introduction(self, topic_id, body):
        topic, unit = self.introduction_topic(topic_id)
        fingerprint = self.request_hash('intro-complete', body, topic_id)
        with self.store.transaction() as tx:
            self.cleanup(tx)
            previous = tx.get('introRequests', body['requestId'])
            if previous:
                if previous['payloadHash'] != fingerprint:
                    raise AppError('REQUEST_CONFLICT', 'This request was already used for a different change.')
                return self.introduction_view(tx, topic, unit)
            lesson = tx.get('introLessons', topic_id)
            if not lesson or lesson['id'] != body['lessonId']:
                raise AppError('INTRO_EXPIRED', 'This introduction changed. Reload it before completing.')
            if not tx.get('topicIntroductions', topic_id):
                tx.put('topicIntroductions', topic_id, {'topicId': topic_id, 'ownerId': self.owner_id,
                    'completedAt': self.now().isoformat(), 'lessonId': lesson['id'],
                    'curriculumVersion': self.course['version']})
            tx.put('introRequests', body['requestId'], {'payloadHash': fingerprint, 'topicId': topic_id})
            return self.introduction_view(tx, topic, unit)

    def ask_introduction(self, topic_id, body):
        topic, unit = self.introduction_topic(topic_id)
        question = body['question'].strip()
        if not question:
            raise AppError('EMPTY_QUESTION', 'Write a question first.', 422)
        fingerprint = self.request_hash('intro-ask', body, topic_id)
        request_id = body['requestId']
        if not self.generation_lock.acquire(blocking=False):
            raise AppError('GENERATION_BUSY', 'Another response is being prepared. Please try again shortly.')
        try:
            with self.store.transaction() as tx:
                self.cleanup(tx)
                previous = tx.get('introTutorRequests', request_id)
                if previous:
                    if previous['payloadHash'] != fingerprint:
                        raise AppError('REQUEST_CONFLICT', 'This request was already used for another question.')
                    return {'answer': previous['answer'], 'messages': previous['messages']}
                lesson = tx.get('introLessons', topic_id)
                if not lesson or lesson['id'] != body['lessonId']:
                    raise AppError('INTRO_CHANGED', 'Reload the introduction before asking a question.')
                chat = tx.get('introChats', topic_id)
                history = chat['messages'] if chat and chat['lessonId'] == lesson['id'] else []
            answer = self.tutor_generator(topic, lesson, history, question)
            messages = (history + [{'role': 'user', 'text': question}, {'role': 'assistant', 'text': answer}])[-12:]
            expires = (self.now() + timedelta(hours=24)).isoformat()
            with self.store.transaction() as tx:
                tx.put('introChats', topic_id, {'id': topic_id, 'ownerId': self.owner_id, 'lessonId': lesson['id'],
                                              'messages': messages, 'expiresAt': expires})
                tx.put('introTutorRequests', request_id, {'id': request_id, 'payloadHash': fingerprint,
                    'answer': answer, 'messages': messages, 'expiresAt': expires})
            return {'answer': answer, 'messages': messages}
        except IntroductionUnavailable as error:
            raise AppError('TUTOR_UNAVAILABLE', str(error), 503) from None
        finally:
            self.generation_lock.release()

    def course_view(self):
        with self.store.transaction() as tx:
            states = tx.all('targets')
            by_requirement = {(s['targetId'], s['facet'], s['skill']): s for s in states}
            introductions = {intro['topicId'] for intro in tx.all('topicIntroductions')}
            profile = tx.get('profiles', self.owner_id) or {}
            maintenance_topics = set(profile.get('maintenanceTopics', []))
        units = []
        for unit in self.course['units']:
            topics = []
            for topic in self.inventory['topics']:
                if topic['unitId'] != unit['id']:
                    continue
                matched = [s for s in states if s['targetId'] in topic['targetIds']]
                # A completed mastery check is moved to maintenanceTopics and
                # its rolling topicProgress record is removed. Keep that
                # canonical state visible on the curriculum checklist.
                checked = topic['id'] in maintenance_topics or topic_mastery(topic, by_requirement)
                topics.append({'id': topic['id'], 'label': topic['label'], 'kind': topic['kind'], 'checked': checked,
                    'state': 'mastered' if checked else 'practising' if any(s.get('evidence') for s in matched) else 'introduced' if matched or topic['id'] in introductions else 'not-started'})
            units.append({'id': unit['id'], 'title': unit['title'], 'goal': unit['goal'], 'level': unit['level'],
                'available': unit['level'] == 'A1', 'topics': topics})
        return {'units': units, 'note': 'A1 is available with Gemini-generated introductions and practice. A2 and B1 remain planned; no CEFR level has been awarded.'}
