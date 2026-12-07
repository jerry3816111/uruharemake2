"""Read-only projection of one completed private runtime row, not an inference engine."""
from hashlib import sha256


def obj(value):
    return value if isinstance(value, dict) else {}


def project_turn(row, previous=None, *, digest=''):
    cognition = obj(row.get('cognition_trace'))
    runtime = obj(cognition.get('runtime_trace'))
    events = runtime.get('blackboard') or []
    logic = obj(row.get('logic'))

    def field(key):
        return obj(runtime.get(key) or logic.get(key))

    turn = row['turn_index']
    reads, writes = [], []
    recall = field('typed_current_preference_recall_p4')
    if (recall.get('answer_use_authorized') is True and recall.get('final_visible_surface_matches_contract') is True
            and recall.get('active_memory_id') and recall.get('localized_value_jp')):
        reads.append({'kind': 'used', 'id': recall['active_memory_id'], 'text': recall['localized_value_jp']})
    if not reads:
        memory = obj(cognition.get('memory_provenance'))
        used = memory.get('passed_to_leftbrain_rows') or memory.get('passed_to_decision_rows') or []
        for entry in used[:2] if isinstance(used, list) else []:
            if isinstance(entry, dict) and (entry.get('text') or entry.get('content')):
                reads.append({'kind': 'passed', 'text': str(entry.get('text') or entry.get('content'))[:110],
                              'id': str(entry.get('id') or entry.get('trace_id') or '')})
    change = field('multilingual_current_preference_p4')
    if change.get('status') == 'typed_current_preference_written' and change.get('current_memory_id') and change.get('current_value'):
        writes.append({'kind': 'current', 'id': change['current_memory_id'], 'text': change['current_value']})
        if change.get('history_preserved') is True and change.get('previous_current_memory_id') and change.get('previous_value'):
            writes.append({'kind': 'historical', 'id': change['previous_current_memory_id'], 'text': change['previous_value']})
    episode = obj(row.get('episode_doc'))
    if episode:
        writes.append({'kind': 'episode', 'text': '這一輪對話已寫入隔離日誌及可回查事件'})
    else:
        writes.append({'kind': 'log', 'text': '輸入、回覆與流程已寫入本機紀錄'})

    temporal = field('runtime_temporal_graph_delivery_p4')
    outcome = field('desired_response_outcome_binding_p4')
    branch = field('counterfactual_pragmatic_branch_m34')
    spec = obj(branch.get('observable_prediction'))
    pending = obj(outcome.get('current_binding'))
    future = obj(temporal.get('future'))
    identity = pending.get('prediction_id')
    policy = pending.get('selected_policy') or spec.get('selected_policy_id')
    expected = spec.get('expected_next_observable_behavior')
    expected_text = {
        'explicit_affirmation_or_continuation_consistent_with_selected_mode': '下一句可能確認，或沿著這種方式繼續',
        'explicit_response_form_choice_or_continued_ambiguity': '下一句可能說明想要哪種回覆，也可能仍不明確',
    }
    labels = {'calibrate_need': '先詢問需要什麼', 'listen_presence': '先聽對方說',
              'solve_regulation': '給一步方法', 'playful_tease': '輕鬆吐槽', 'care_physiology': '先關照身體狀態'}
    prediction = {'status': 'unavailable'}
    if (future.get('status') == 'committed_outcome_locked' and future.get('outcome_accessed') is False
            and pending.get('status') == 'pending' and identity and temporal.get('commitment_hash')):
        prediction = {'status': 'sealed', 'id': identity, 'policy': labels.get(policy, policy),
                      'commitment': temporal['commitment_hash'],
                      'text': expected_text.get(expected, '等待下一句支持、否定，或維持未知')}

    verification = {'status': 'unavailable'}
    prior = obj(obj(previous).get('prediction'))
    resolved = obj(outcome.get('previous_resolution'))
    resolved_id = resolved.get('prediction_id') or resolved.get('previous_prediction_id')
    if prior.get('status') == 'sealed' and resolved_id and resolved_id == prior.get('id'):
        actual = resolved.get('outcome')
        verdict = obj(temporal.get('present')).get('previous_outcome_verification')
        if actual == verdict and actual in {'supported', 'contradicted', 'unknown'}:
            verification = {'status': actual, 'id': resolved_id, 'prior_turn': previous['turn'],
                            'policy': prior.get('policy')}
    elif prior.get('status') == 'sealed':
        verification = {'status': 'unlinked', 'id': prior.get('id'), 'prior_turn': previous['turn']}

    return {'turn': turn, 'user': row['user_text'], 'reply': row['assistant_reply'],
            'source_digest': digest or sha256(f"{row['user_text']}\0{row['assistant_reply']}".encode()).hexdigest(),
            'trace_count': len(events), 'reads': reads, 'writes': writes,
            'prediction': prediction, 'verification': verification,
            'latency_seconds': field('runtime_latency_m19').get('user_wait_seconds')}
