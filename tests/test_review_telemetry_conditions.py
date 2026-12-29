import pathlib
import unittest

import yaml

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / '.github/workflows/biggiepockets-review.yml'


class SynthesisTelemetryStepsTest(unittest.TestCase):
    def setUp(self):
        steps = yaml.safe_load(WORKFLOW.read_text())['jobs']['synthesis']['steps']
        self.names = [step.get('name') for step in steps]
        self.conditions = {step.get('name'): step.get('if') for step in steps}

    def test_attribution_is_skipped_when_the_review_pass_never_ran(self):
        self.assertEqual(self.conditions['Attribute the run to OpenRouter endpoints'],
                         "always() && steps.synthesis.outcome != 'skipped'")

    def test_metrics_are_skipped_when_the_job_stopped_before_the_prompts_resolved(self):
        self.assertEqual(self.conditions['Report review metrics to Datadog LLM Obs'],
                         "always() && steps.resolve.outcome == 'success'")

    def test_attribution_retries_do_not_delay_the_verdict(self):
        order = [self.names.index(name) for name in (
            'Submit review as BiggiePockets',
            'Attribute the run to OpenRouter endpoints',
            'Report review metrics to Datadog LLM Obs')]
        self.assertEqual(order, sorted(order))


if __name__ == '__main__':
    unittest.main()
