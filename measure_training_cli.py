"""Measure one complete unofficial solver experiment from a parent process.

Run with the Python environment containing OpenSpiel. The child uses that same
interpreter. Output includes its full report and the parent-measured duration.
"""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import time


def stage_total(report):
    """Validate timing fields before using them in the parent accounting."""
    records = report.get('records') if isinstance(report, dict) else None
    if not isinstance(records, list) or not records:
        raise ValueError('records must be a nonempty list')
    total = 0.0
    for index, row in enumerate(records):
        for key in ('construction_seconds', 'training_seconds', 'evaluation_seconds'):
            value = row.get(key) if isinstance(row, dict) else None
            try:
                valid = (type(value) in (int, float) and value >= 0
                         and math.isfinite(value))
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError(f'records[{index}].{key} must be a finite nonnegative number')
            total += value
            if not math.isfinite(total):
                raise ValueError('summed stage durations must be finite')
    return total


def main():
    directory = Path(__file__).resolve().parent
    command = [sys.executable, 'timed_training.py', '--seconds', '1',
               '--seeds', '17', '29', '43']
    source_path = directory / 'timed_training.py'
    source_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    wrapper_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    start = time.perf_counter()
    try:
        completed = subprocess.run(command, cwd=directory, capture_output=True,
                                   text=True, check=True)
    except subprocess.CalledProcessError as error:
        print(f'Training process failed (exit {error.returncode}).', file=sys.stderr)
        if error.stderr:
            print(error.stderr, file=sys.stderr, end='')
        raise SystemExit(1) from None
    elapsed = time.perf_counter() - start
    try:
        final_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    except OSError:
        final_hash = None
    if final_hash != source_hash:
        print('Training source changed or became unreadable during measurement; '
              'discarding report.', file=sys.stderr)
        raise SystemExit(1)
    try:
        report = json.loads(completed.stdout)
    except json.JSONDecodeError:
        print('Training process returned invalid JSON.', file=sys.stderr)
        if completed.stderr:
            print(completed.stderr, file=sys.stderr, end='')
        raise SystemExit(1) from None
    try:
        measured = stage_total(report)
    except ValueError as error:
        print(f'Training process returned invalid timing report: {error}.', file=sys.stderr)
        if completed.stderr:
            print(completed.stderr, file=sys.stderr, end='')
        raise SystemExit(1) from None
    print(json.dumps({
        'scope': 'One child process, including startup, output capture and exit',
        'command': ['python', *command[1:]],
        'parent_elapsed_seconds': elapsed,
        'sum_child_stage_seconds': measured,
        'outside_child_stages_seconds': elapsed - measured,
        'timed_training_sha256': source_hash,
        'measurement_wrapper_sha256': wrapper_hash,
        'limitations': 'Single local observation; uncontrolled background load. '
                      'Parent JSON parsing and writing this report occur after the timer.',
        'child_stderr': completed.stderr,
        'child_report': report,
    }, indent=2))


if __name__ == '__main__':
    main()
