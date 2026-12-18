"""Observable investigation state and decision validation; no evaluator access."""
from copy import deepcopy
import json

from .prompts import INVESTIGATION_OBJECTIVES
from .schemas import obj, validate

VERSION = 'investigation-v2-phase1-r2'
MAX_DECISION_BYTES = 12288
MAX_QUESTIONS = 8
MAX_FINISH_RECONSIDERATIONS = 1
OBJECTIVE_IDS = [item['id'] for item in INVESTIGATION_OBJECTIVES]


def bounded_string(length=400):
    return dict(type='string', maxLength=length)


def strings(maximum, *, choices=None, minimum=0):
    item = dict(type='string')
    if choices is not None:
        item['enum'] = list(choices)
    return dict(type='array', items=item, minItems=minimum, maxItems=maximum)


def initial_state():
    return dict(objectives=[dict(id=key, status='unexamined', summary='', evidence_ids=[])
                            for key in OBJECTIVE_IDS], questions=[])


def decision_schema(available):
    objective = obj(dict(id=dict(type='string', enum=OBJECTIVE_IDS),
        status=dict(type='string', enum=['unexamined','in_progress','satisfied','limited']),
        summary=bounded_string(), evidence_ids=strings(100)))
    question = obj(dict(id=bounded_string(48), objective_id=dict(type='string', enum=OBJECTIVE_IDS),
        question=bounded_string(), status=dict(type='string', enum=['open','answered','deferred']),
        explanation=bounded_string(800), evidence_ids=strings(100), candidate_resources=strings(100)))
    state = obj(dict(objectives=dict(type='array', items=objective,
        minItems=len(OBJECTIVE_IDS), maxItems=len(OBJECTIVE_IDS)),
        questions=dict(type='array', items=question, maxItems=MAX_QUESTIONS)))
    review = obj(dict(resources=strings(len(available), choices=available, minimum=1), reason=bounded_string(1200)))
    question_review = obj(dict(question_id=bounded_string(48),
        next_resource=dict(type=['string','null'], enum=[None,*available]),
        expected_information=bounded_string(800), answer_would_change_assessment=dict(type='boolean'),
        reason_for_deferral=bounded_string(1200)))
    completion = obj(dict(reason=bounded_string(1600), unresolved_questions=bounded_string(1600),
        question_reviews=dict(type='array', items=question_review, maxItems=MAX_QUESTIONS),
        unread_resources=dict(type='array', items=review, maxItems=8)))
    completion['type'] = ['object','null']
    return obj(dict(action=dict(type='string', enum=['observe','finish']),
        resource=dict(type=['string','null'], enum=[None,*available]),
        purpose=bounded_string(), objective_ids=strings(len(OBJECTIVE_IDS), choices=OBJECTIVE_IDS, minimum=1),
        question_ids=strings(MAX_QUESTIONS), investigation=state, completion=completion))


def validate_decision(decision, previous, observations, available):
    """Check observable consistency, not the semantic adequacy of model judgments."""
    validate(decision, decision_schema(available))
    if len(json.dumps(decision,ensure_ascii=False,sort_keys=True).encode()) > MAX_DECISION_BYTES:
        raise ValueError('Investigation decision exceeds state/history bound')
    finish = decision['action'] == 'finish'
    if finish != (decision['resource'] is None):
        raise ValueError('Invalid action/resource combination')
    if not decision['purpose'].strip():
        raise ValueError('Investigation action needs an intended purpose')
    state = decision['investigation']
    keys = [item['id'] for item in state['objectives']]
    if len(set(keys)) != len(keys) or set(keys) != set(OBJECTIVE_IDS):
        raise ValueError('Every investigation objective must be retained once')
    questions = {item['id']:item for item in state['questions']}
    if len(questions) != len(state['questions']) or any(not key.strip() for key in questions):
        raise ValueError('Question IDs must be nonempty and unique')
    for item in previous['questions']:
        current = questions.get(item['id'])
        if current is None or any(current[key] != item[key] for key in ('question','objective_id')):
            raise ValueError('Existing material questions cannot be dropped or renamed')
        if not set(item['candidate_resources']) <= set(current['candidate_resources']):
            raise ValueError('Retain prior question candidates; append new followups instead of replacing them')
    evidence = {item['id'] for item in observations}
    discovered = set(available) | {item['resource'] for item in observations}
    for item in [*state['objectives'], *state['questions']]:
        refs = item['evidence_ids']
        if len(set(refs)) != len(refs) or not set(refs) <= evidence:
            raise ValueError('Investigation state has invalid evidence citations')
    for item in state['objectives']:
        if item['status'] != 'unexamined' and not item['summary'].strip():
            raise ValueError('Objective updates need a summary')
        if item['status'] == 'satisfied' and not item['evidence_ids']:
            raise ValueError('Satisfied objectives need evidence')
    for question in questions.values():
        if not question['question'].strip() or not set(question['candidate_resources']) <= discovered:
            raise ValueError('Question needs text and discovered candidate resources')
        if question['status'] != 'open' and not question['explanation'].strip():
            raise ValueError('Answered or deferred questions need an explanation')
        if question['status'] == 'answered' and not question['evidence_ids']:
            raise ValueError('Answered questions need evidence')
    if not set(decision['question_ids']) <= questions.keys():
        raise ValueError('Action references an unknown question')
    if len(set(decision['objective_ids'])) != len(decision['objective_ids']) or \
            len(set(decision['question_ids'])) != len(decision['question_ids']):
        raise ValueError('Action links must be unique')
    if any(questions[key]['objective_id'] not in decision['objective_ids'] for key in decision['question_ids']):
        raise ValueError('Action questions must belong to its selected objectives')
    completion = decision['completion']
    if not finish:
        if completion is not None:
            raise ValueError('Observation actions cannot declare completion')
        return deepcopy(state)
    if completion is None or not completion['reason'].strip() or not completion['unresolved_questions'].strip():
        raise ValueError('Voluntary completion needs an explicit review')
    if any(item['status'] not in ('satisfied','limited') for item in state['objectives']):
        raise ValueError('Review every objective before voluntarily finishing')
    if any(item['status'] == 'open' for item in questions.values()):
        raise ValueError('Answer or explicitly defer material questions before finishing')
    reviewed = []
    for group in completion['unread_resources']:
        if not group['reason'].strip():
            raise ValueError('Unread resource dispositions need a reason')
        reviewed.extend(group['resources'])
    if set(reviewed) != set(available) or len(reviewed) != len(set(reviewed)):
        raise ValueError('Review the entire unread frontier once; grouping is allowed')
    validate_finish_questions(state,completion,observations,available)
    return deepcopy(state)


def action_history(decisions):
    """Current state is sent once; historical snapshots remain in host artifacts."""
    return [{key:value for key,value in decision.items() if key != 'investigation'}
            for decision in decisions]


class PrematureCompletion(ValueError):
    """A valid decision contract still proposes leaving actionable material work."""
    def __init__(self, questions, resources, reason):
        super().__init__(reason)
        self.feedback = dict(reason=reason, required_questions=deepcopy(questions),
                             followup_resources=sorted(resources))


def question_followups(question, observations, available):
    """Resolve observed redirect chains from model-selected question candidates."""
    paths=set(question['candidate_resources']);redirects=set()
    changed=True
    while changed:
        changed=False
        for observation in observations:
            target=observation.get('location')
            if observation['resource'] in paths and target in observation.get('links',[]):
                redirects.add(target)
                if target not in paths:
                    paths.add(target);changed=True
    return paths & set(available), redirects & set(available)


def validate_finish_questions(state, completion, observations, available):
    deferred={q['id']:q for q in state['questions'] if q['status']=='deferred'}
    reviews={r['question_id']:r for r in completion['question_reviews']}
    if set(reviews)!=set(deferred) or len(reviews)!=len(completion['question_reviews']):
        raise ValueError('Review each deferred question exactly once')
    for key,question in deferred.items():
        review=reviews[key];followups,redirects=question_followups(question,observations,available)
        if not review['expected_information'].strip() or not review['reason_for_deferral'].strip():
            raise ValueError('Question review needs expected information and a deferral reason')
        if (followups and review['next_resource'] not in followups) or (not followups and review['next_resource'] is not None):
            raise ValueError('Identify the best discovered unread followup, or null if none exists')
        if redirects:
            raise PrematureCompletion(state['questions'],redirects,
                'An unread redirect destination remains for a deferred material question; a redirect does not establish that its destination requires credentials.')
        if followups and review['answer_would_change_assessment']:
            raise PrematureCompletion(state['questions'],followups,
                'The proposed followup could materially change the assessment; investigate it before voluntarily finishing.')


def required_state(state, feedback):
    """A rejected finish cannot erase newly declared material questions on reconsideration."""
    required=deepcopy(state)
    by_id={q['id']:q for q in required['questions']}
    for question in (feedback or {}).get('required_questions',[]):
        if question['id'] not in by_id:
            required['questions'].append(deepcopy(question));by_id[question['id']]=required['questions'][-1]
        else:
            prior=by_id[question['id']]
            prior['candidate_resources']=list(dict.fromkeys([*prior['candidate_resources'],*question['candidate_resources']]))
    return required
