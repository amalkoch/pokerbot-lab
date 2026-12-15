# Reproduce the Kuhn policy evaluation

This walkthrough evaluates the public, unofficial two-player Kuhn practice
policies using simulated chips. Run the commands from the repository root
with Python 3.9 or newer. The commands below use the standard library.

## Check the implementation

Run the tests before interpreting a strategy comparison.

```sh
python3 -m unittest -q
```

A minimal installation skips nine optional research tests. The remaining
tests cover the practice engine, math, exact evaluator and policy/table
agreement. Investigate any failure before continuing.

## Reproduce the fixed opponent comparison

```sh
python3 compare_policies.py --candidate low_bluff --baseline mixed --opponents cautious calling random --seeds 1101 1102 1103 1104 1105 --pairs 2000
```

This command plays 120,000 hands across two versions, three opponents, five
seeds and both seats. In each record, check both versions'
`invalid_or_failed_actions` arrays. Every count should be zero.

Read `per_opponent` before `equal_weight_pool`. The reported delta is
candidate minus baseline in net chips per hand.

| Opponent | Expected mean delta |
| --- | ---: |
| cautious | -0.04425 |
| calling | +0.05950 |
| random | -0.02580 |

The pool mean is approximately -0.00351667 with a descriptive seed-block
standard error of 0.00218445. The reduced-bluff candidate gains against the
calling policy and loses against the other two policies. The recorded
promotion rule rejects it.

These seeds reproduce an existing experiment and have already been inspected.
Choose fresh evaluation seeds before tuning a new candidate. Scores reproduce
for the same implementation and random streams. Local timing measurements
vary with machine load.

## Evaluate an optimal response to each fixed table

```sh
python3 kuhn_response.py
```

Expected output:

```text
mixed: opponent chips/hand first=-1/36, second=1/9, seat average=1/24
low_bluff: opponent chips/hand first=1/36, second=5/36, seat average=1/12
```

Here the sign describes the responding opponent's gain. Positive means the
evaluated strategy loses that many chips on average. Average the two seats
to remove the positional advantage. Each seat's response maximizes expected
payoff across all deals while observing only its own card and public history.

The opponent's equal-seat expected gain doubles when jack bluffs fall from
1/3 to 1/6. This explains why a gain against the calling baseline is insufficient
to establish robustness against a wider range of opponents.

## Keep enough evidence to reproduce a decision

Record the code revision with `git rev-parse HEAD`, the command, all
opponent deltas, action failure counts and your keep/reject decision. Keep
timing observations with their machine and runtime context. Apply these
results to the specified Kuhn model and fixed policies.

Verified on November 23, 2026 with 120,000 hands, zero action failures and the
exact values above. The minimal-environment suite ran 62 tests with nine
optional research skips.

## Sensitivity to the opponent population

Let q be the fraction of calling opponents and split the remaining weight
equally between cautious and random. Using the saved comparison, the estimated
low_bluff advantage in simulated chips per hand is

    delta(q) = q * 0.05950 + (1-q) * (-0.04425 - 0.02580) / 2
             = -0.035025 + 0.094525 * q

The estimated mean crosses zero at q = 0.370537, or about 37.05% callers.
This crossing assumes the remaining two opponent types have equal weights.

| Caller share | Estimated low_bluff minus mixed | Seed-block standard error |
| --- | ---: | ---: |
| 0% | -0.035025 | 0.003588 |
| Exactly one third | -0.003517 | 0.002184 |
| 50% | +0.0122375 | 0.001624 |
| 100% | +0.059500 | 0.001975 |

Reproduce these values from the saved records:

```sh
python3 - <<'PY'
import json
import statistics

with open('low_bluff_holdout.json') as source:
    report = json.load(source)

for q in (0, 1 / 3, 0.5, 1):
    weights = {'calling': q, 'cautious': (1-q)/2, 'random': (1-q)/2}
    blocks = [
        sum(weights[row['opponent']] * row['delta_chips_per_hand']
            for row in report['records'] if row['seed'] == seed)
        for seed in report['seeds']
    ]
    mean = statistics.mean(blocks)
    error = statistics.stdev(blocks) / len(blocks) ** 0.5
    print(f'{q:.6f}: delta={mean:.7f}, standard_error={error:.6f}')
PY
```

Weight the observations within each seed before estimating uncertainty. This
retains dependence between opponent comparisons sharing a deal seed. Five
seed blocks provide a descriptive standard error. The 37.05% crossing is a
point estimate from this sample, with uncertainty in its location.

This retrospective sensitivity exercise uses the existing 120,000-hand report.
The weights describe hypothetical populations. Choosing a candidate requires
evidence about the actual opponent population and fresh evaluation data.
Changing weights after inspecting results also changes the evaluation
objective, so record that choice explicitly.

### Influence of individual seed blocks

Leave out one seed block at a time, including all three opponents for that
seed, then recompute the caller-share crossing from the remaining four blocks.
This measures how much each observed block influences the estimated threshold.

| Omitted seed | Caller share at zero estimated advantage |
| --- | ---: |
| 1101 | 38.781950% |
| 1102 | 37.483266% |
| 1103 | 35.609103% |
| 1104 | 36.522600% |
| 1105 | 36.770692% |

```sh
python3 - <<'PY'
import json
import statistics

with open('low_bluff_holdout.json') as source:
    report = json.load(source)

for omitted in report['seeds']:
    means = {
        opponent: statistics.mean(
            row['delta_chips_per_hand'] for row in report['records']
            if row['opponent'] == opponent and row['seed'] != omitted)
        for opponent in report['opponents']
    }
    other = (means['cautious'] + means['random']) / 2
    slope = means['calling'] - other
    if slope == 0:
        print(omitted, 'No unique crossing')
        continue
    crossing = -other / slope
    if 0 <= crossing <= 1:
        residual = crossing * means['calling'] + (1-crossing) * other
        assert abs(residual) < 1e-12
        print(f'{omitted}: {crossing:.6%}')
    else:
        print(omitted, 'Crossing outside feasible caller shares')
PY
```

Removing a single block moves the estimate between 35.61% and 38.78%.
That range describes this leave-one-block-out exercise only. A confidence
interval would require a justified statistical procedure and assumptions.
The five calculations overlap heavily because each retains four of the same
five original blocks. Keep the full-sample estimate alongside this diagnostic
and collect fresh blocks to investigate sampling uncertainty further.

## Replication on 20 additional seeds

On November 27, the same fixed policies were evaluated using seeds 2701–2720,
2,000 paired deals per match, and the same three opponents. The seed range
and hand count were chosen before running this replication. The
[full report](results/low_bluff_replication.json) retains all 60 opponent/seed
records, local timings, source revision and SHA-256 hashes.

| Opponent | Mean low_bluff minus mixed | Seed-block standard error |
| --- | ---: | ---: |
| cautious | -0.0407875 | 0.0008684 |
| calling | +0.0553500 | 0.0004968 |
| random | -0.0188375 | 0.0032413 |
| Equal-weight pool | -0.0014250 | 0.0010701 |

All 480,000 simulated hands completed with zero invalid/failed actions.
The direction of each opponent-level mean matches the original experiment.
The pool difference is small relative to its uncertainty, so the sample alone
provides limited evidence about the sign of the pool's expected advantage.
The exact Kuhn response calculation remains a separate evaluation objective.

Reproduce the sampled comparison from the repository root:

```sh
python3 - <<'PY'
import json
from compare_policies import compare
result = compare('low_bluff', 'mixed', ['cautious', 'calling', 'random'],
                 range(2701, 2721), pairs=2000)
print(json.dumps(result, indent=2))
PY
```

The report is a fixed-policy replication. These seeds are now observed and
should be treated as development data if used to choose future policy changes.
Timing values depend on the local machine. The results describe unofficial
Kuhn practice against the specified opponents.

## Exact expected values against the fixed opponents

Run `python3 kuhn_matchup.py` to enumerate the six deals and all action
branches using the declared probability tables and exact fractions. The
candidate's result averages its two seats. This calculation assumes each
policy follows its table independently at every decision.

| Opponent | Exact low_bluff minus mixed | 20-seed replication estimate |
| --- | ---: | ---: |
| cautious | -1/24 = -0.04166667 | -0.0407875 |
| calling | 1/18 = +0.05555556 | +0.0553500 |
| random | -1/48 = -0.02083333 | -0.0188375 |
| Equal-weight pool | -1/432 = -0.00231481 | -0.0014250 |

The replication's pool estimate is about 0.00088981 chips per hand above the
exact value, compared with its descriptive standard error of 0.00107009.
The exact calculation establishes a small negative pool advantage under these
specific tables and equal opponent weights. This comparison supplies a check
on the simulation's sampling error.

Using the exact opponent values, the caller-share crossing with equal weights
on the other two types is 9/25, or 36%. The earlier 37.05% estimate and its
leave-one-block-out values illustrate variation from sampled deals and actions.
The opponent population assumptions still determine which comparison applies.

Tests compare deterministic table matchups with the practice engine over all
six deals, check the equilibrium value of -1/18 for the first seat, and check
seat-swapping signs. The tables for these fixed opponents are explicit in
`kuhn_matchup.py` and should be reviewed if their executable policies change.

The random opponent also has a deterministic table-agreement check. For all
12 card/history observations, the test enumerates both uniform choice indices,
checks the offered actions and verifies the resulting 1/2 probability in the
analysis table. A deliberate mutation that always returns the first action
fails all 12 observations. Changes to the opponent's sampling mechanism require
reviewing this check alongside the declared table.

An exhaustive engine cross-check also evaluates each of the five executable
policies against random in both seat assignments. It enumerates six deals and
216 equally likely random-draw sequences per matchup, for 12,960 engine runs
across ten cases. Six probability bins represent the current 1/6, 1/3 and 1/2
thresholds exactly. Unused trailing draws preserve the weight of shorter hands.
All case averages equal the table evaluator's exact fractions and all action
failure counts are zero. This check depends on the current probability
thresholds and the three-decision maximum of this Kuhn game.

## One-second solver budgets

The December 2 local run extends the earlier 0.2-second update-loop experiment
to a requested one second per solver. Both games use CFR, CFR+ and external
MCCFR with three repeats, rotating execution order. Run:

```sh
.venv/bin/python timed_training.py --seconds 1 --seeds 17 29 43
```

The [complete report](results/timed_training_1s.json) contains all 18 runs,
iteration counts, setup/evaluation times, environment, source hash and command.
Median exploitability across the three repeats is:

| Practice game | CFR | CFR+ | External MCCFR |
| --- | ---: | ---: | ---: |
| Kuhn | 0.00004081 | 0.00000439 | 0.00145727 |
| Leduc | 0.06173311 | 0.00741852 | 0.11362290 |

Each median is below the corresponding value in the earlier 0.2-second report.
CFR+ has the lowest median for both games in this run. These runs occurred on
different dates with uncontrolled background load, so comparisons also reflect
runtime conditions. Three repeats provide limited evidence about variability.
CFR repeats measure timing variation, while external MCCFR also uses random
seeds. Compare metrics within the same game.

The largest observed update-loop overshoot was 5.2611 ms. The timer checks
between updates, and construction and evaluation times are reported separately.
A first attempt overlapped with unit tests and was discarded for that reason.
The retained complete run started after those tests finished, with no other
assistant-started test or benchmark running alongside it. All 67 tests passed.
These are offline practice training measurements on local hardware.

### Variation across solver repeats

Observed ranges from the three retained repeats per algorithm and game:

| Game | Algorithm | Exploitability minimum–maximum | Iteration minimum–maximum |
| --- | --- | ---: | ---: |
| kuhn_poker | cfr | 0.00003507–0.00004139 | 40025–43646 |
| kuhn_poker | cfr_plus | 0.00000377–0.00000506 | 38674–48255 |
| kuhn_poker | external_mccfr | 0.00132380–0.00193984 | 308712–372513 |
| leduc_poker | cfr | 0.05768587–0.06970000 | 135–177 |
| leduc_poker | cfr_plus | 0.00704776–0.00749721 | 147–154 |
| leduc_poker | external_mccfr | 0.10880449–0.11478512 | 47562–52972 |

Within each game, every observed CFR+ value is below every CFR value, and
every CFR value is below every external MCCFR value. The observed ranges
support the median ordering for this particular run. Three repeats and one
machine leave substantial limits on generalization.

Iteration counts also vary despite the common requested time budget. For
CFR and CFR+, this changes the deterministic training trajectory's stopping
point. External MCCFR additionally varies its random samples. Its much larger
iteration count comes from a different update procedure, so compare final
exploitability and measured time when assessing quality per training budget.

These minima and maxima summarize observed repeats. They do not estimate a
confidence interval or isolate the effects of random seed, execution order
and background load. To reproduce the ranges from the saved report:

```sh
python3 - <<'PYCODE'
import json

with open('results/timed_training_1s.json') as source:
    records = json.load(source)['records']
for game in ('kuhn_poker', 'leduc_poker'):
    for algorithm in ('cfr', 'cfr_plus', 'external_mccfr'):
        rows = [row for row in records
                if row['game'] == game and row['algorithm'] == algorithm]
        values = [row['exploitability'] for row in rows]
        counts = [row['iterations'] for row in rows]
        print(game, algorithm, min(values), max(values), min(counts), max(counts))
PYCODE
```

### Measured setup, training and evaluation cost

The following medians use milliseconds and the same 18 retained runs. The
combined column is the median of each run's sum of the three measured stages.

| Game | Algorithm | Setup ms | Training ms | Evaluation ms | Combined ms |
| --- | --- | ---: | ---: | ---: | ---: |
| kuhn_poker | cfr | 0.024 | 1000.019 | 0.163 | 1000.208 |
| kuhn_poker | cfr_plus | 0.019 | 1000.016 | 0.145 | 1000.183 |
| kuhn_poker | external_mccfr | 0.014 | 1000.002 | 0.142 | 1000.158 |
| leduc_poker | cfr | 3.290 | 1003.148 | 26.826 | 1033.955 |
| leduc_poker | cfr_plus | 3.267 | 1003.644 | 27.460 | 1033.727 |
| leduc_poker | external_mccfr | 0.006 | 1000.009 | 27.350 | 1027.366 |

The Leduc combined medians are approximately 1.027–1.034 seconds for a
one-second requested update budget. Exact exploitability evaluation accounts
for roughly 27 ms per run. In Kuhn the measured setup and evaluation costs
are much smaller. Budget a complete experiment using all measured stages.

Adding stage medians can differ from the median combined time because the
middle-ranked run can change across stages. Compute each run's total first.
These totals cover solver construction, the update loop and final evaluation.
Imports, game loading, serialization, process startup and other surrounding
work are outside these timers. A full end-to-end runtime measurement would
also include those costs. Quality rankings above remain comparisons under the
requested update-loop budget, with the measured additional costs reported here.

Reproduce the combined medians:

```sh
python3 - <<'PYCODE'
import json
import statistics
with open('results/timed_training_1s.json') as source:
    records = json.load(source)['records']
fields = ('construction_seconds', 'training_seconds', 'evaluation_seconds')
for game in ('kuhn_poker', 'leduc_poker'):
    for algorithm in ('cfr', 'cfr_plus', 'external_mccfr'):
        totals = [1000 * sum(row[key] for key in fields) for row in records
                  if row['game'] == game and row['algorithm'] == algorithm]
        print(game, algorithm, f'{statistics.median(totals):.3f} ms')
PYCODE
```

### Complete CLI experiment timing

Run `.venv/bin/python measure_training_cli.py` to launch the existing
one-second, 18-run experiment in a child process using the same interpreter.
The parent timer begins before launch and ends after the child exits and its
output is captured. A failed child raises an error instead of reporting success.

The [December 10 observation](results/training_cli_timing.json) measured
18.485153 seconds overall and 18.310492 seconds summed across the child stage
timers. The residual was 0.174661 seconds. It includes imports, game creation,
other untimed child work, output serialization and capture, startup and exit.
This residual cannot identify the cost of any individual uninstrumented step.
Parent-side JSON parsing and saving the final report occur after the timer.

The report retains all 18 child results, environment details and the solver
script hash. All runs completed with positive iteration counts and finite
exploitability. This single local observation has uncontrolled background load.
It shows the boundary of the measurement and supplies a command for repeated
measurement when planning full experiment budgets.

If the measured child fails, the wrapper exits unsuccessfully and prints the
child's exit status and captured diagnostic to stderr. Invalid JSON also
produces an explicit error. These failures produce no success report on stdout.
On success, child warnings remain available in the report's `child_stderr`.
CLI tests exercise these paths with short real child processes, including a
failure after partial stdout and a successful report with a warning.

The wrapper also requires a nonempty list of records with finite, nonnegative
numeric construction, training and evaluation durations. Missing fields, boolean
or string values, negative durations, NaN, infinity and an overflowing total
fail with a diagnostic and no stdout report. Zero durations remain valid.
This validates timing accounting only; it does not validate solver quality or
enforce the expected experiment size. A successful child exit alone is not
evidence that its measurements are usable.

New measurements record SHA-256 hashes of both the training script and the
measurement wrapper, captured before the timer starts. The training script is
checked again after the timer stops; a changed or missing file discards the
report. These checks catch persistent edits during a run, not transient edits
that are reverted before the final check or changes in imported dependencies.
Compare hashes, child environment metadata, command and measurement boundaries
before comparing runs. Matching metadata alone does not control background load.
Older saved reports may lack the wrapper hash; do not infer it retroactively.

### Repeat complete measurements before comparing runtime

Use three complete invocations as a small descriptive pilot. Run them
sequentially on the same machine and power mode, with no intentional concurrent
training or test suite. Keep the first invocation: this protocol measures fresh
processes and does not discard a slow run as a warmup. Record background activity
and power/thermal conditions separately; the environment fields do not capture
all of these. Three runs provide a range, not a confidence interval or proof of
stable performance.

From the repository root, the following command creates a new temporary folder,
keeps each raw report, checks comparison metadata and prints median/min/max in
seconds. It requires the existing OpenSpiel environment and takes roughly a
minute on the machine used for the earlier observation. If any invocation fails,
it stops; retain the folder and investigate rather than silently retrying until
three successful results appear.

```sh
.venv/bin/python - <<'PYCODE'
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

folder = Path(tempfile.mkdtemp(prefix='pokerbot-timing-'))
print('Reports:', folder, flush=True)
reports = []
for repeat in range(3):
    result = subprocess.run([sys.executable, 'measure_training_cli.py'],
                            capture_output=True, text=True)
    (folder / f'run-{repeat + 1}.stdout').write_text(result.stdout)
    (folder / f'run-{repeat + 1}.stderr').write_text(result.stderr)
    result.check_returncode()
    reports.append(json.loads(result.stdout))

reference = reports[0]
for report in reports[1:]:
    for key in ('command', 'scope', 'timed_training_sha256',
                'measurement_wrapper_sha256'):
        if report[key] != reference[key]:
            raise ValueError(f'Incomparable runs: {key} differs')
    if report['child_report']['environment'] != reference['child_report']['environment']:
        raise ValueError('Incomparable runs: environment differs')
for key in ('parent_elapsed_seconds', 'sum_child_stage_seconds',
            'outside_child_stages_seconds'):
    values = [report[key] for report in reports]
    print(key, 'median', statistics.median(values), 'min', min(values), 'max', max(values))
PYCODE
```

Compare the three metrics separately. A median residual is the median of the
per-run residuals, not generally the difference of the other two medians.
The 18 solver records inside one invocation are different workloads, not 18
independent observations of complete process runtime. Fixed seeds also do not
fix iteration counts under a wall-clock budget. Keep solver quality and iteration
counts alongside runtime when interpreting changes; a faster complete process
alone does not establish a stronger policy. For comparisons across revisions,
record the intended source differences explicitly and keep the remaining
conditions fixed instead of bypassing the same-version checks without explanation.

### Quality varies even when total runtime barely changes

The [December 14 three-run pilot](results/training_cli_pilot.json) retains all
54 solver records and the three complete timing envelopes. Its source hashes
match commit `b4da47b`; Python 3.11.15 and OpenSpiel 2.0.2 ran on macOS ARM64.
These are the previously collected observations, not a new training experiment.
All three runs used the same command, seeds, source hashes and reported environment.

For each game and algorithm, first take the median of its three records within
one complete invocation. The table reports the minimum and maximum of those
three invocation medians. It does not pool nine observations into independent
replicates, and the iteration and quality endpoints need not come from the same
record or invocation. Lower exploitability is better within each game.

| Game | Algorithm | Range of median iterations | Range of median exploitability |
| --- | --- | ---: | ---: |
| kuhn_poker | cfr | 45,995–49,396 | 3.1095621e-05–3.7980826e-05 |
| kuhn_poker | cfr_plus | 48,432–49,877 | 4.1666974e-06–5.8188949e-06 |
| kuhn_poker | external_mccfr | 360,042–375,230 | 0.0011933422–0.0019593551 |
| leduc_poker | cfr | 176–182 | 0.056991034–0.061540376 |
| leduc_poker | cfr_plus | 150–152 | 0.0071120594–0.0074065631 |
| leduc_poker | external_mccfr | 51,756–52,144 | 0.10021815–0.11068304 |

Total process runtime varied only from 18.351 to 18.439 seconds, while Kuhn
external-sampling MCCFR's median exploitability ranged from 0.0011933 to
0.0019594. A fixed time budget keeps elapsed time similar while allowing different
numbers of updates and different resulting policies. Even deterministic CFR
variants can end on different iterations. The same MCCFR seeds do not eliminate
this effect when the stopping iteration changes.

CFR+ had the lowest median exploitability in each of these three invocations
for both games. That is a description of this small, one-second-budget pilot,
not evidence of general superiority or tournament strength. The pilot does not
isolate scheduling, thermal effects or other sources of variation.

Recompute the table without OpenSpiel or further training:

```sh
python3 - <<'PYCODE'
import json
import statistics
from pathlib import Path
reports = json.loads(Path('results/training_cli_pilot.json').read_text())['reports']
for game in ('kuhn_poker', 'leduc_poker'):
    for algorithm in ('cfr', 'cfr_plus', 'external_mccfr'):
        groups = [[row for row in report['child_report']['records']
                   if row['game'] == game and row['algorithm'] == algorithm]
                  for report in reports]
        ranges = []
        for metric in ('iterations', 'exploitability'):
            medians = [statistics.median(row[metric] for row in group) for group in groups]
            ranges.append((min(medians), max(medians)))
        print(game, algorithm, *ranges)
PYCODE
```
