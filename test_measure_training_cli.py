"""Exercise the real CLI with tiny child scripts, avoiding solver training."""
import json
import hashlib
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

    def test_invalid_timing_reports_never_emit_success(self):
        malformed = [None, [], {}, {'records': []}, {'records': {}},
                     {'records': [None]}, {'records': [{}]}]
        for value in (None, True, '1', -1, float('nan'), float('inf'),
                      -float('inf'), 10 ** 400):
            for key in ('construction_seconds', 'training_seconds', 'evaluation_seconds'):
                row = dict.fromkeys(('construction_seconds', 'training_seconds',
                                     'evaluation_seconds'), 0)
                row[key] = value
                malformed.append({'records': [row]})
        malformed.append({'records': [dict.fromkeys(
            ('construction_seconds', 'training_seconds', 'evaluation_seconds'), 1e308)]})
        for report in malformed:
            with self.subTest(report=report):
                result = self.run_child(
                    "import sys\nprint('child diagnostic', file=sys.stderr)\n"
                    + 'print(' + repr(json.dumps(report)) + ')\n')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
                self.assertIn('invalid timing report', result.stderr)
                self.assertIn('child diagnostic', result.stderr)
                self.assertNotIn('Traceback', result.stderr)

    def test_nonzero_durations_are_summed_across_records(self):
        report = {'records': [dict(construction_seconds=1, training_seconds=0.5,
                                   evaluation_seconds=0.25)] * 2}
        source = 'print(' + repr(json.dumps(report)) + ')\n'
        result = self.run_child(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output['sum_child_stage_seconds'], 3.5)
        self.assertEqual(output['timed_training_sha256'],
                         hashlib.sha256(source.encode()).hexdigest())
        self.assertEqual(output['measurement_wrapper_sha256'], hashlib.sha256(
            Path(__file__).with_name('measure_training_cli.py').read_bytes()).hexdigest())
        self.assertEqual(output['outside_child_stages_seconds'],
                         output['parent_elapsed_seconds'] - 3.5)

    def test_changed_or_deleted_source_discards_report(self):
        for mutation in ("Path(__file__).write_text('# changed')", "Path(__file__).unlink()"):
            with self.subTest(mutation=mutation):
                result = self.run_child(
                    'from pathlib import Path\n' + mutation + '\n'
                    + 'print(' + repr(json.dumps({'records': [dict(
                        construction_seconds=0, training_seconds=0,
                        evaluation_seconds=0)]})) + ')\n')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
                self.assertIn('source changed or became unreadable', result.stderr)
                self.assertNotIn('Traceback', result.stderr)
