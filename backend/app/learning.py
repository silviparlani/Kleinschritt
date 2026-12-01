"""Deterministic review and readiness policy; no model-owned progress."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

INTERVALS = [1, 3, 7, 14, 30, 60]
POLICY = 'review-v1'


def study_day(now, timezone='Asia/Kolkata'):
    return now.astimezone(ZoneInfo(timezone)).date().isoformat()


def introduced(now):
    return {'stage': -1, 'dueAt': (now + timedelta(days=1)).isoformat(),
            'lastAppliedStudyDay': None, 'lapses': 0, 'policyVersion': POLICY}


def schedule(state, outcome, assisted, now, timezone='Asia/Kolkata', rating=None):
    day = study_day(now, timezone)
    if outcome in {'uncertain', 'notObserved'}:
        return state, 'no-evidence'
    if state and state['lastAppliedStudyDay'] == day:
        return state, 'already-reviewed-today'
    if state and datetime.fromisoformat(state['dueAt']) > now:
        return state, 'not-due'
    result = dict(state or introduced(now))
    if outcome in {'incorrect', 'partial'} or assisted:
        stage, days = -1, 1
        result['lapses'] += 1
    elif rating == 'hard':
        stage = result['stage']
        days = max(1, (INTERVALS[stage] if stage >= 0 else 1) // 2)
    else:
        step = 2 if rating == 'easy' and result['stage'] >= 0 else 1
        stage = min(5, result['stage'] + step)
        days = INTERVALS[stage]
    result.update(stage=stage, dueAt=(now + timedelta(days=days)).isoformat(),
                  lastAppliedStudyDay=day, lastAppliedAt=now.isoformat())
    return result, 'applied'


def readiness(evidence):
    # The input is already scoped to one target/facet/skill.
    eligible, seen = [], set()
    for row in sorted(evidence, key=lambda e: e['createdAt'], reverse=True):
        pair = (row['studyDay'], row['variantFamilyId'])
        if row['assisted'] or row['outcome'] in {'uncertain', 'notObserved'} or pair in seen:
            continue
        seen.add(pair)
        eligible.append(row)
        if len(eligible) == 5:
            break
    return (len(eligible) == 5 and sum(e['outcome'] == 'correct' for e in eligible) >= 4
            and len({e['studyDay'] for e in eligible}) >= 2
            and len({e['variantFamilyId'] for e in eligible}) >= 3)


def mastered_target(state):
    """App-defined mastery: independent, varied success plus spaced recall.

    Being due is not a failure. A review lapse resets the review stage; the
    learner can regain mastery through later successful scheduled reviews.
    """
    if not state or not readiness(state.get('evidence', [])):
        return False
    if (state.get('review') or {}).get('stage', -1) < 1:
        return False
    evidence = state.get('evidence', [])
    scheduled_days = {e['studyDay'] for e in evidence
                      if e.get('reviewApplied') is True and e['outcome'] == 'correct' and not e['assisted']}
    if len(scheduled_days) < 2:
        return False
    recent = sorted((e for e in evidence if not e['assisted'] and e['outcome'] not in {'uncertain', 'notObserved'}),
                    key=lambda e: e['createdAt'], reverse=True)
    # Two recent failures need renewed practice, even when early practice did
    # not change the scheduling stage. Do not erase the historical evidence.
    return not (len(recent) >= 2 and all(e['outcome'] in {'incorrect', 'partial'} for e in recent[:2]))


def topic_mastery(topic, states):
    """Aggregate exact required target/facet/skill records, never manual ticks."""
    requirements = topic.get('assessmentRequirements', [])
    pairs = {(r['targetId'], r['skill']) for r in requirements}
    expected = {(target, skill) for target in topic.get('targetIds', []) for skill in topic.get('requiredSkills', [])}
    keys = {(r['targetId'], facet, r['skill']) for r in requirements for facet in r.get('facets', [])}
    if not expected or pairs != expected or not keys or any(not r.get('facets') for r in requirements):
        return False
    return all(mastered_target(states.get(key)) for key in keys)
