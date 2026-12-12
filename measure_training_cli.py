"""Measure one complete unofficial solver experiment from a parent process.

Run with the Python environment containing OpenSpiel. The child uses that same
interpreter. Output includes its full report and the parent-measured duration.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


def main():
    directory = Path(__file__).resolve().parent
    command = [sys.executable, 'timed_training.py', '--seconds', '1',
               '--seeds', '17', '29', '43']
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
        report = json.loads(completed.stdout)
    except json.JSONDecodeError:
        print('Training process returned invalid JSON.', file=sys.stderr)
        if completed.stderr:
            print(completed.stderr, file=sys.stderr, end='')
        raise SystemExit(1) from None
    stages = ('construction_seconds', 'training_seconds', 'evaluation_seconds')
    measured = sum(row[key] for row in report['records'] for key in stages)
    print(json.dumps({
        'scope': 'One child process, including startup, output capture and exit',
        'command': ['python', *command[1:]],
        'parent_elapsed_seconds': elapsed,
        'sum_child_stage_seconds': measured,
        'outside_child_stages_seconds': elapsed - measured,
        'timed_training_sha256': hashlib.sha256(
            (directory / 'timed_training.py').read_bytes()).hexdigest(),
        'limitations': 'Single local observation; uncontrolled background load. '
                      'Parent JSON parsing and writing this report occur after the timer.',
        'child_stderr': completed.stderr,
        'child_report': report,
    }, indent=2))


if __name__ == '__main__':
    main()
