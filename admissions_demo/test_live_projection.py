import unittest

from admissions_demo.live_projection import project_turn


def row(turn, **logic):
    return {'turn_index': turn, 'user_text': 'input', 'assistant_reply': 'reply',
            'cognition_trace': {'runtime_trace': {'blackboard': [{}, {}]}}, 'logic': logic}


class LiveProjection(unittest.TestCase):
    def test_no_commitment_and_no_visible_answer_use_are_not_promoted(self):
        item = project_turn(row(1, typed_current_preference_recall_p4={
            'answer_use_authorized': True, 'active_memory_id': 'actual-id', 'localized_value_jp': 'actual',
        }))
        self.assertEqual(item['prediction'], {'status': 'unavailable'})
        self.assertEqual(item['reads'], [])
        self.assertEqual(item['writes'][0]['kind'], 'log')

    def test_exact_prediction_links_and_unknown_is_not_supported(self):
        prior = project_turn(row(1, runtime_temporal_graph_delivery_p4={
            'future': {'status': 'committed_outcome_locked', 'outcome_accessed': False},
            'commitment_hash': 'sealed-hash'}, desired_response_outcome_binding_p4={
                'current_binding': {'status': 'pending', 'selected_policy': 'calibrate_need', 'prediction_id': 'p1-1'}}))
        self.assertEqual(prior['prediction']['commitment'], 'sealed-hash')
        for result in ('supported', 'contradicted', 'unknown'):
            with self.subTest(result=result):
                nxt = row(2, desired_response_outcome_binding_p4={'previous_resolution': {'prediction_id': 'p1-1', 'outcome': result}},
                          runtime_temporal_graph_delivery_p4={'present': {'previous_outcome_verification': result}})
                self.assertEqual(project_turn(nxt, prior)['verification']['status'], result)
                nxt['logic']['desired_response_outcome_binding_p4']['previous_resolution']['prediction_id'] = 'wrong'
                self.assertEqual(project_turn(nxt, prior)['verification']['status'], 'unlinked')

    def test_update_keeps_both_ids_and_only_authorized_visible_recall_counts(self):
        change = project_turn(row(4, multilingual_current_preference_p4={'status': 'typed_current_preference_written',
            'current_memory_id': 'new', 'current_value': 'new value', 'history_preserved': True,
            'previous_current_memory_id': 'old', 'previous_value': 'old value'}))
        self.assertEqual([p.get('id') for p in change['writes'][:2]], ['new', 'old'])
        recall = project_turn(row(5, typed_current_preference_recall_p4={
            'answer_use_authorized': True, 'final_visible_surface_matches_contract': True,
            'active_memory_id': 'new', 'localized_value_jp': 'new value'}), change)
        self.assertEqual(recall['reads'], [{'kind': 'used', 'id': 'new', 'text': 'new value'}])


if __name__ == '__main__':
    unittest.main()
