import unittest
from fractions import Fraction
from itertools import permutations, product
import random

from kuhn_matchup import expected_payoff, seat_average, opponent_profiles
from kuhn_response import baseline
from pokerbot_lab import LEGAL, Observation, POLICIES, play_hand


class MatchupTests(unittest.TestCase):
    def test_deterministic_tables_match_engine_all_deals(self):
        tables = opponent_profiles()
        for first in ('cautious', 'calling'):
            for second in ('cautious', 'calling'):
                total = sum(play_hand(cards, (POLICIES[first], POLICIES[second]),
                                      (random.Random(0), random.Random(1)))[0]
                            for cards in permutations(range(3), 2))
                self.assertEqual(expected_payoff(tables[first], tables[second]),
                                 Fraction(total, 6))

    def test_equilibrium_value_and_seat_sign(self):
        third = Fraction(1, 3)
        equilibrium = {'': (third, 0, 1), 'k': (third, 0, 1),
                       'b': (0, third, 1), 'kb': (0, 2 * third, 1)}
        self.assertEqual(expected_payoff(equilibrium, equilibrium), -Fraction(1, 18))
        self.assertEqual(seat_average(equilibrium, equilibrium), 0)
        mixed = baseline(third)
        self.assertEqual(seat_average(mixed, equilibrium),
                         -seat_average(equilibrium, mixed))

    def test_malformed_table_is_rejected(self):
        with self.assertRaises(ValueError):
            expected_payoff({}, baseline(Fraction(1, 3)))

    def test_random_opponent_table_matches_each_uniform_choice(self):
        # Enumerate both equally likely choice indices for every observation.
        # The restricted RNG also catches changes to the sampling mechanism.
        class ChoiceIndex:
            def __init__(self, index, actions):
                self.index = index
                self.actions = actions
                self.calls = 0

            def choice(self, options):
                if tuple(options) != self.actions:
                    raise AssertionError("Random opponent changed choice weights or actions")
                self.calls += 1
                return options[self.index]

        profile = opponent_profiles()['random']
        for history, actions in LEGAL.items():
            for card in range(3):
                with self.subTest(history=history, card=card):
                    observation = Observation(card, history, len(history) % 2, actions)
                    outcomes = []
                    for index in range(len(actions)):
                        rng = ChoiceIndex(index, actions)
                        outcomes.append(POLICIES['random'](observation, rng))
                        self.assertEqual(rng.calls, 1)
                    self.assertTrue(all(action in actions for action in outcomes))
                    probability = Fraction(outcomes.count(actions[1]), len(actions))
                    self.assertEqual(probability, profile[history][card])

    def test_stochastic_matchups_match_exhaustive_engine_outcomes(self):
        # Six equiprobable bins represent the policies' 1/6, 1/3 and 1/2
        # thresholds exactly. A hand consumes at most three random draws.
        # Unused trailing draws repeat shorter paths with correct weight.
        class DrawSequence:
            def __init__(self, bins):
                self.bins = iter(bins)

            def random(self):
                return (next(self.bins) + 0.5) / 6

            def choice(self, options):
                if len(options) != 2:
                    raise AssertionError("Expected two legal actions")
                return options[next(self.bins) // 3]

        tables = opponent_profiles()
        tables.update(mixed=baseline(Fraction(1, 3)),
                      low_bluff=baseline(Fraction(1, 6)))
        for name in tables:
            for first, second in ((name, 'random'), ('random', name)):
                with self.subTest(first=first, second=second):
                    total = 0
                    failures = [0, 0]
                    for cards in permutations(range(3), 2):
                        for bins in product(range(6), repeat=3):
                            rng = DrawSequence(bins)
                            total += play_hand(
                                cards, (POLICIES[first], POLICIES[second]),
                                (rng, rng), failures=failures)[0]
                    self.assertEqual(failures, [0, 0])
                    self.assertEqual(Fraction(total, 6 * 6**3),
                                     expected_payoff(tables[first], tables[second]))
