import unittest
from systems.support_triage import evaluate


class EvaluationTests(unittest.TestCase):
    def test_abstention_and_joint_metrics(self):
        try:
            result = evaluate.evaluate()
        except KeyError:
            self.fail('evaluation must use triage intent/urgency, not scaffold label')
        self.assertIn('joint_accuracy', result)
        self.assertGreaterEqual(result['cases'], 10)
        self.assertGreater(result['expected_abstentions'], 0)
        self.assertGreater(result['abstention_recall'], 0)
        self.assertLess(result['joint_accuracy'], 1.0)
        self.assertEqual(len(result['failures']), 2)
