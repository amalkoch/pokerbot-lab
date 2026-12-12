"""Exercise the real CLI with tiny child scripts, avoiding solver training."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class MeasurementCliTests(unittest.TestCase):
    def run_child(self, source):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            wrapper = Path(__file__).with_name('measure_training_cli.py')
            (directory / wrapper.name).write_text(wrapper.read_text())
            (directory / 'timed_training.py').write_text(source)
            return subprocess.run([sys.executable, str(directory / wrapper.name)],
                                  capture_output=True, text=True, check=False)

    def test_child_failure_exposes_diagnostic_without_success_report(self):
        result = self.run_child(
            "import sys\nprint('partial output')\n"
            "print('Missing optional dependency', file=sys.stderr)\nsys.exit(7)\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('exit 7', result.stderr)
        self.assertIn('Missing optional dependency', result.stderr)

    def test_invalid_json_exposes_failure(self):
        result = self.run_child("print('not a JSON report')\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('invalid JSON', result.stderr)

    def test_success_keeps_child_report_and_warning(self):
        report = {'records': [{'construction_seconds': 0,
                               'training_seconds': 0, 'evaluation_seconds': 0}]}
        result = self.run_child(
            "import sys\nprint('example warning', file=sys.stderr)\n"
            + 'print(' + repr(json.dumps(report)) + ')\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output['child_report'], report)
        self.assertIn('example warning', output['child_stderr'])
        self.assertGreater(output['parent_elapsed_seconds'], 0)
        self.assertEqual(output['sum_child_stage_seconds'], 0)
