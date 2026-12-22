import tempfile
import unittest
from pathlib import Path

from matchmaking_service import MatchmakingError, MatchmakingStore


class MatchmakingStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "queue.sqlite3")
        self.store = MatchmakingStore(self.db, rating_window=300)

    def tearDown(self):
        self.tmp.cleanup()

    def test_queue_persists_across_instances(self):
        self.store.join("uuid-a", "doubles", 2, 1000, source="minecraft")
        other = MatchmakingStore(self.db)
        self.assertEqual(other.queue_status("doubles", 2)["count"], 1)

    def test_duplicate_player_rejected(self):
        self.store.join("uuid-a", "solo", 1, 1000)
        with self.assertRaises(MatchmakingError):
            self.store.join("uuid-a", "doubles", 2, 1000)

    def test_party_not_split_and_arena_reserved(self):
        self.store.register_arenas(["map-a"])
        self.store.join("a", "doubles", 2, 1000, "party-1")
        self.store.join("b", "doubles", 2, 1010, "party-1")
        self.store.join("c", "doubles", 2, 1020)
        self.store.join("d", "doubles", 2, 1030)
        result = self.store.form_match("doubles", 2)
        self.assertTrue(result["formed"])
        self.assertTrue(any({"a", "b"}.issubset(set(t)) for t in result["teams"]))
        self.assertEqual(self.store.queue_status("doubles", 2)["count"], 0)

    def test_no_arena_does_not_start_match(self):
        for i in range(4):
            self.store.join(str(i), "doubles", 2, 1000 + i)
        with self.assertRaises(MatchmakingError):
            self.store.form_match("doubles", 2)
        self.assertEqual(self.store.queue_status("doubles", 2)["count"], 4)

    def test_rating_window(self):
        self.store.register_arenas(["map-a"])
        for pid, rating in [("a", 100), ("b", 110), ("c", 120), ("d", 900)]:
            self.store.join(pid, "doubles", 2, rating)
        self.assertFalse(self.store.form_match("doubles", 2)["formed"])

    def test_state_transitions(self):
        self.store.register_arenas(["map-a"])
        for i in range(4):
            self.store.join(str(i), "doubles", 2, 1000 + i)
        match = self.store.form_match("doubles", 2)
        self.assertTrue(match["formed"])
        self.store.set_match_state(match["match_id"], "in_progress")
        self.store.set_match_state(match["match_id"], "completed")
        with self.assertRaises(MatchmakingError):
            self.store.set_match_state(match["match_id"], "in_progress")


if __name__ == "__main__":
    unittest.main()
