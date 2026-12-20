"""Tests for the draw. Pure Python: no database needed. Seeded, so never flaky."""
import random
import unittest

from exchange.draw import DrawImpossible, draw, remove_dropout


def assert_valid(test, result, people, excluded=frozenset()):
    """Everyone gives once, everyone receives once, no self, no excluded pair."""
    test.assertEqual(sorted(result), sorted(people))
    test.assertEqual(sorted(result.values()), sorted(people))
    for g, r in result.items():
        test.assertNotEqual(g, r)
        test.assertNotIn((g, r), excluded)


def both_ways(*pairs):
    return {p for a, b in pairs for p in [(a, b), (b, a)]}


class DrawTests(unittest.TestCase):
    def test_valid_for_many_sizes_and_seeds(self):
        for n in range(2, 30):
            for seed in range(20):
                people = list(range(n))
                assert_valid(self, draw(people, rng=random.Random(seed)), people)

    def test_exclusions_are_respected(self):
        people = list(range(6))
        excluded = both_ways((0, 1), (2, 3), (4, 5))  # three couples
        for seed in range(200):
            assert_valid(self, draw(people, excluded, random.Random(seed)), people, excluded)

    def test_finds_the_only_valid_draw(self):
        # Only 0->1->2->3->0 is allowed. Shuffle-and-retry would usually miss it.
        people = [0, 1, 2, 3]
        excluded = {(g, r) for g in people for r in people if r != (g + 1) % 4}
        for seed in range(50):
            self.assertEqual(draw(people, excluded, random.Random(seed)), {0: 1, 1: 2, 2: 3, 3: 0})

    def test_impossible_names_the_most_limited_person(self):
        with self.assertRaises(DrawImpossible) as ctx:
            draw(["asha", "ben", "chen"], {("asha", "ben"), ("asha", "chen")})
        self.assertEqual(ctx.exception.most_limited, "asha")

    def test_fewer_than_two_people_is_impossible(self):
        for people in ([], ["solo"]):
            with self.assertRaises(DrawImpossible):
                draw(people)


class DropoutTests(unittest.TestCase):
    def test_only_three_givers_change(self):
        people = list(range(10))
        for seed in range(100):
            rng = random.Random(seed)
            before = draw(people, rng=rng)
            after = remove_dropout(before, 0, rng=rng)
            left = people[1:]
            assert_valid(self, after, left)
            changed = [g for g in left if after[g] != before[g]]
            self.assertEqual(len(changed), 3)  # the dropout's Santa + 2 helpers

    def test_new_person_does_not_reveal_dropouts_receiver(self):
        # G must not always get the dropout's old receiver, or G could work it out.
        people = list(range(10))
        got_dropouts_receiver = 0
        for seed in range(300):
            rng = random.Random(seed)
            before = draw(people, rng=rng)
            santa = next(g for g, r in before.items() if r == 0)
            after = remove_dropout(before, 0, rng=rng)
            got_dropouts_receiver += after[santa] == before[0]
        self.assertTrue(0 < got_dropouts_receiver < 300 * 0.6)

    def test_small_groups(self):
        for n in (3, 4):
            people = list(range(n))
            for seed in range(50):
                rng = random.Random(seed)
                after = remove_dropout(draw(people, rng=rng), 0, rng=rng)
                assert_valid(self, after, people[1:])

    def test_tight_exclusions_fall_back_to_full_redraw(self):
        people = list(range(6))
        excluded = both_ways((1, 2), (3, 4), (1, 3))
        for seed in range(100):
            rng = random.Random(seed)
            after = remove_dropout(draw(people, excluded, rng), 0, excluded, rng)
            assert_valid(self, after, people[1:], excluded)

    def test_last_two_cannot_lose_one(self):
        with self.assertRaises(DrawImpossible):
            remove_dropout({"a": "b", "b": "a"}, "a")
