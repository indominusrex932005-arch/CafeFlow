import random
import unittest

from cafeflow.models import Order
from cafeflow.scheduling import ALGORITHMS, simulate


def order(id, arrival=0, duration=10, priority=5, drink=1, qty=1):
    return Order(id, drink, f"Drink {drink}", duration, qty, arrival, priority)


class SchedulingTests(unittest.TestCase):
    def test_fcfs_hand_calculated(self):
        result = simulate([order("A", 0, 10), order("B", 1, 2), order("C", 2, 1)])
        self.assertEqual([(r.order.id, r.start, r.finish, r.waiting, r.turnaround) for r in result.rows],
                         [("A", 0, 10, 0, 10), ("B", 10, 12, 9, 11), ("C", 12, 13, 10, 11)])
        self.assertAlmostEqual(result.average_wait, 19 / 3)
        self.assertAlmostEqual(result.average_turnaround, 32 / 3)

    def test_sjf_is_non_preemptive(self):
        result = simulate([order("A", 0, 10), order("B", 1, 2), order("C", 2, 1)], "SJF")
        self.assertEqual([(r.order.id, r.start, r.finish) for r in result.rows],
                         [("A", 0, 10), ("C", 10, 11), ("B", 11, 13)])

    def test_idle_periods(self):
        r = simulate([order("A", 10, 5), order("B", 100, 2)], "SJF")
        self.assertEqual([(s.start, s.finish) for s in r.segments], [(10, 15), (100, 102)])
        self.assertEqual(r.busy, 7)
        self.assertEqual(r.finish, 102)

    def test_ties_preserve_input_sequence_not_lexical_id(self):
        for alg in ALGORITHMS:
            r = simulate([order("Z"), order("A"), order("M")], alg, batching=False)
            self.assertEqual([x.order.id for x in r.rows], ["Z", "A", "M"])

    def test_priority_selects_lowest_number(self):
        r = simulate([order("A", priority=3), order("B", priority=1), order("C", priority=2)],
                     ALGORITHMS[2], batching=False)
        self.assertEqual([x.order.id for x in r.rows], ["B", "C", "A"])

    def test_aging_promotes_long_waiting_order(self):
        data = [order("busy", 0, 100, 1), order("old", 0, 10, 10), order("new", 90, 10, 2)]
        aged = simulate(data, ALGORITHMS[2], aging_interval=10, batching=False)
        unaged = simulate(data, ALGORITHMS[2], aging_interval=1000, batching=False)
        self.assertEqual([r.order.id for r in aged.rows], ["busy", "old", "new"])
        self.assertEqual([r.order.id for r in unaged.rows], ["busy", "new", "old"])
        self.assertEqual(aged.rows[1].effective_priority, 1)

    def test_batch_duration_rounds_up_and_shares_completion(self):
        r = simulate([order("A"), order("B"), order("C", drink=2)], ALGORITHMS[2], batch_factor=.75)
        self.assertEqual(r.segments[0].order_ids, ("A", "B"))
        self.assertEqual([(x.start, x.finish) for x in r.rows[:2]], [(0, 18), (0, 18)])
        self.assertEqual(r.busy, 28)

    def test_batch_does_not_include_future_arrivals(self):
        r = simulate([order("A"), order("B", arrival=1)], ALGORITHMS[2])
        self.assertEqual(len(r.segments), 2)
        self.assertEqual(r.rows[1].start, 10)

    def test_batch_limit(self):
        r = simulate([order(str(i)) for i in range(5)], ALGORITHMS[2], max_batch=2)
        self.assertEqual([len(s.order_ids) for s in r.segments], [2, 2, 1])

    def test_batch_respects_service_snapshot(self):
        r = simulate([order("A", duration=10), order("B", duration=20)], ALGORITHMS[2])
        self.assertEqual(len(r.segments), 2)

    def test_quantity_and_batch_toggle(self):
        o = order("A", duration=10, qty=3)
        self.assertEqual(simulate([o], ALGORITHMS[2]).finish, 25)
        self.assertEqual(simulate([o], ALGORITHMS[2], batching=False).finish, 30)
        self.assertEqual(simulate([o], "FCFS").finish, 30)

    def test_batch_factor_one_saves_no_work(self):
        data = [order("A", qty=3), order("B", qty=2)]
        self.assertEqual(simulate(data, ALGORITHMS[2], batch_factor=1).busy, 50)

    def test_empty(self):
        for alg in ALGORITHMS:
            r = simulate([], alg)
            self.assertEqual((r.average_wait, r.average_turnaround, r.max_wait, r.finish), (0, 0, 0, 0))

    def test_invalid_input(self):
        cases = [[order("A", arrival=-1)], [order("A", duration=0)], [order("A", priority=0)],
                 [order("A", qty=0)], [order("A"), order("A")]]
        for data in cases:
            with self.assertRaises(ValueError):
                simulate(data)
        for factor in (0, 1.1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                simulate([], batch_factor=factor)

    def test_randomized_resource_and_time_invariants(self):
        rng = random.Random(6)
        for scenario in range(25):
            data = [order(str(i), rng.randrange(500), rng.randrange(1, 100), rng.randrange(1, 11),
                          rng.randrange(1, 5), rng.randrange(1, 4)) for i in range(120)]
            original = list(data)
            for alg in ALGORITHMS:
                r = simulate(data, alg, aging_interval=30)
                self.assertEqual(len(r.rows), len(data))
                self.assertEqual({x.order.id for x in r.rows}, {x.id for x in data})
                self.assertTrue(all(x.start >= x.order.arrival and x.finish > x.start for x in r.rows))
                self.assertTrue(all(a.finish <= b.start for a, b in zip(r.segments, r.segments[1:])))
                self.assertEqual(sum(len(s.order_ids) for s in r.segments), len(data))
                self.assertTrue(all(x.waiting >= 0 and x.turnaround >= x.waiting for x in r.rows))
            self.assertEqual(data, original)


if __name__ == "__main__":
    unittest.main()
