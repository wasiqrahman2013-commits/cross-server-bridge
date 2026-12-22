import unittest

from matchmaking.core import MatchmakingCore, MatchState, QueueError, QueueKey


class MatchmakingCoreTests(unittest.TestCase):
    def setUp(self):
        self.core = MatchmakingCore(["arena-a", "arena-b"], rating_window=300)
        self.key = QueueKey("doubles", 2)

    def join_four(self):
        for i, rating in enumerate([1000, 1050, 1100, 1150]):
            self.core.join(self.key, f"p{i}", rating)

    def test_forms_match_and_reserves_arena(self):
        self.join_four()
        match = self.core.form_match(self.key)
        self.assertIsNotNone(match)
        self.assertEqual(sum(map(len, match.teams)), 4)
        self.assertEqual(len(self.core.queue_snapshot(self.key)), 0)
        second = self.core.form_match(self.key)
        self.assertIsNone(second)

    def test_arena_released_after_completion(self):
        self.join_four()
        match = self.core.form_match(self.key)
        self.core.set_match_state(match.match_id, MatchState.IN_PROGRESS)
        self.core.set_match_state(match.match_id, MatchState.COMPLETED)
        self.join_four()
        self.assertIsNotNone(self.core.form_match(self.key))

    def test_parties_are_not_split(self):
        self.core.join(self.key, "a", 1000, "party-1")
        self.core.join(self.key, "b", 1020, "party-1")
        self.core.join(self.key, "c", 1030)
        self.core.join(self.key, "d", 1040)
        match = self.core.form_match(self.key)
        self.assertTrue(any({"a", "b"}.issubset(set(team)) for team in match.teams))

    def test_rejects_duplicate_queue_membership(self):
        self.core.join(self.key, "a", 1000)
        with self.assertRaises(QueueError):
            self.core.join(QueueKey("solo", 1), "a", 1000)

    def test_rating_window_prevents_match(self):
        for player, rating in [("a", 100), ("b", 110), ("c", 120), ("d", 900)]:
            self.core.join(self.key, player, rating)
        self.assertIsNone(self.core.form_match(self.key))

    def test_leave_removes_member(self):
        self.core.join(self.key, "a", 1000)
        self.assertTrue(self.core.leave("a"))
        self.assertFalse(self.core.leave("a"))

    def test_invalid_state_transition_rejected(self):
        self.join_four()
        match = self.core.form_match(self.key)
        with self.assertRaises(QueueError):
            self.core.set_match_state(match.match_id, MatchState.COMPLETED)


if __name__ == "__main__":
    unittest.main()
