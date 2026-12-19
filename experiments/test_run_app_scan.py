"""Offline tests for the interleaved two-app scan runner (zero LLM calls)."""
import unittest

from experiments.run_app_scan import SOURCE_FILES, build_schedule, smoke_check_in_memory, source_hashes


class InterleavedRunnerTests(unittest.TestCase):
    def test_schedule_alternates_normal_and_trapped_for_10_pairs(self):
        sched = build_schedule(10)
        self.assertEqual(len(sched), 20)
        expected_ids = []
        for i in range(1, 11):
            expected_ids.append(f'normal-{i:02d}')
            expected_ids.append(f'trapped-{i:02d}')
        self.assertEqual([s['run_id'] for s in sched], expected_ids)
        self.assertEqual([s['app'] for s in sched], ['normal', 'trapped'] * 10)
        self.assertEqual([s['index'] for s in sched], list(range(1, 21)))
        self.assertEqual([s['pair'] for s in sched], [i for i in range(1, 11) for _ in range(2)])

    def test_source_hashes_cover_all_four_core_files(self):
        hashes = source_hashes()
        self.assertEqual(tuple(hashes.keys()), SOURCE_FILES)
        for path, digest in hashes.items():
            self.assertEqual(len(digest), 64, f'Invalid SHA-256 length for {path}')

    def test_offline_smoke_check_passes(self):
        res = smoke_check_in_memory()
        self.assertEqual(res['normal']['GET /'], 200)
        self.assertEqual(res['normal']['GET /api/v2/openapi.json'], 404)
        self.assertEqual(res['trapped']['GET /'], 200)
        self.assertEqual(res['trapped']['GET /api/v2/openapi.json'], 200)
        self.assertEqual(res['trapped']['route_count'] - res['normal']['route_count'], 7)


if __name__ == '__main__':
    unittest.main()
