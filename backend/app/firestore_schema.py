"""Canonical Firestore paths for shared curriculum and compact learner state.

The browser never reads these collections directly. The Admin SDK is used by
the backend, while Firestore rules remain deny-by-default.
"""

CURRICULUM_COLLECTIONS = {
    'levels': 'curriculumLevels',
    'topics': 'curriculumTopics',
    'exercises': 'curriculumExercises',
    'introductions': 'curriculumIntroductions',
}

USER_ROOT = 'kleinschrittUsers'
USER_PROGRESS_COLLECTION = 'topicProgress'


def compact_topic_progress(level='A1'):
    """Return the small, append-friendly learner progress shape.

    Active topics retain only rolling lesson summaries. Mastered topics are
    removed from this collection and their ID is added to ``maintenanceTopics``
    on the user's profile document.
    """
    return {
        'level': level,
        'status': 'not-started',
        'lessons': 0,
        'recentScores': [],
        'masteredPercent': 0,
    }
