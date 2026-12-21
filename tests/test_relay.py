"""A1 to A4: relay, node, lease and stats behaviour."""
import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

from helpers import FakeModel, get, post  # noqa: E402
from nodc import node as nodemod  # noqa: E402
from nodc.relay import Relay, start  # noqa: E402


def job(i):
    return {"id": "q%d" % i, "messages": [{"role": "user", "content": "question %d" % i}], "max_tokens": 8}


def wait_done(url, batch_id, total, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        _, st = get("%s/batch?id=%s" % (url, batch_id))
        if st["done"] == total:
            return st
        time.sleep(0.05)
    raise AssertionError("batch not done: %r" % st)


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.relay = Relay(lease_s=5.0, price_out_per_mtok=0.1206, price_label="test price")
        self.server, self.url = start(self.relay, "127.0.0.1", 0)
        self.model = FakeModel(text="The answer is B.", completion_tokens=7)
        self.stops = []

    def tearDown(self):
        for s in self.stops:
            s.set()
        self.server.shutdown()
        self.server.server_close()
        self.model.close()

    def run_node(self, name):
        stop = threading.Event()
        self.stops.append(stop)
        t = threading.Thread(target=nodemod.run_node,
                             kwargs=dict(relay_url=self.url, backend_url=self.model.url, model="fake",
                                         name=name, stop=stop, wait_s=0.5),
                             daemon=True)
        t.start()
        return stop

    def test_a1_job_flows_through_one_node(self):
        self.run_node("laptop-1")
        code, b = post(self.url + "/batch", {"jobs": [job(1)]})
        self.assertEqual(code, 200)
        st = wait_done(self.url, b["batch_id"], 1)
        self.assertEqual(st["results"], {"q1": "The answer is B."})

    def test_a2_expired_lease_requeues_and_late_result_refused(self):
        self.relay.lease_s = 0.3
        _, joined = post(self.url + "/join", {"name": "silent", "hw": "test"})
        _, b = post(self.url + "/batch", {"jobs": [job(1)]})
        code, leased = get("%s/next?node=%s&wait=1" % (self.url, joined["node_id"]))
        self.assertEqual(code, 200)
        self.assertEqual(leased["qid"], "q1")
        time.sleep(0.5)  # silent node misses its lease
        self.run_node("laptop-2")
        st = wait_done(self.url, b["batch_id"], 1)
        self.assertEqual(list(st["results"].keys()), ["q1"])
        code, _ = post(self.url + "/result", {"node": joined["node_id"], "job_id": leased["job_id"],
                                             "lease": leased["lease"], "text": "late",
                                             "completion_tokens": 3, "seconds": 1.0})
        self.assertEqual(code, 409)
        _, st = get("%s/batch?id=%s" % (self.url, b["batch_id"]))
        self.assertEqual(st["results"]["q1"], "The answer is B.")
        self.assertEqual(st["total"], 1)

    def test_a3_stats_sum_tokens_and_cost_and_board(self):
        self.run_node("laptop-1")
        self.run_node("laptop-2")
        _, b = post(self.url + "/batch", {"jobs": [job(i) for i in range(10)]})
        wait_done(self.url, b["batch_id"], 10)
        _, s = get(self.url + "/stats")
        self.assertEqual(s["total_tokens"], 70)
        self.assertEqual(sum(n["tokens"] for n in s["nodes"]), 70)
        self.assertEqual(sum(n["jobs"] for n in s["nodes"]), 10)
        for n in s["nodes"]:
            self.assertEqual(n["tokens"], 7 * n["jobs"], n)  # per-node attribution, not just the total
        self.assertAlmostEqual(s["cost_usd"], 70 * 0.1206 / 1e6, places=12)
        self.assertEqual(s["price"]["label"], "test price")
        code, html = get(self.url + "/")
        self.assertEqual(code, 200)
        self.assertIn("<html", html.lower())
        self.assertIn("/stats", html)

    def test_a4_bench_report_appears(self):
        _, joined = post(self.url + "/join", {"name": "laptop-1", "hw": "test"})
        code, _ = post(self.url + "/bench", {"node": joined["node_id"], "tok_s": 42.5})
        self.assertEqual(code, 200)
        _, s = get(self.url + "/stats")
        node = [n for n in s["nodes"] if n["node_id"] == joined["node_id"]][0]
        self.assertEqual(node["tok_s_bench"], 42.5)

    def test_bench_function_posts_measurement(self):
        tok_s = nodemod.bench(relay_url=self.url, backend_url=self.model.url, model="fake", name="b")
        self.assertGreater(tok_s, 0)
        _, s = get(self.url + "/stats")
        self.assertEqual(len([n for n in s["nodes"] if n["tok_s_bench"]]), 1)

    def test_same_ids_in_two_batches_both_finish(self):
        # regression: the race reruns the same questions; ids must not collide across batches
        self.run_node("laptop-1")
        _, b1 = post(self.url + "/batch", {"jobs": [job(1), job(2)]})
        code, b2 = post(self.url + "/batch", {"jobs": [job(1), job(2)]})
        self.assertEqual(code, 200)
        st1 = wait_done(self.url, b1["batch_id"], 2)
        st2 = wait_done(self.url, b2["batch_id"], 2)
        self.assertEqual(sorted(st1["results"]), ["q1", "q2"])
        self.assertEqual(sorted(st2["results"]), ["q1", "q2"])

    def test_duplicate_id_within_one_batch_refused(self):
        code, _ = post(self.url + "/batch", {"jobs": [job(1), job(1)]})
        self.assertEqual(code, 400)

    def test_bench_then_serve_is_one_laptop(self):
        # regression: the bench result must belong to the node that serves
        stop = threading.Event()
        self.stops.append(stop)
        threading.Thread(target=nodemod.run_node,
                         kwargs=dict(relay_url=self.url, backend_url=self.model.url, model="fake",
                                     name="laptop-1", stop=stop, wait_s=0.5, bench_first=True),
                         daemon=True).start()
        _, b = post(self.url + "/batch", {"jobs": [job(1)]})
        wait_done(self.url, b["batch_id"], 1)
        _, s = get(self.url + "/stats")
        self.assertEqual(len(s["nodes"]), 1)
        self.assertIsNotNone(s["nodes"][0]["tok_s_bench"])
        self.assertEqual(s["nodes"][0]["jobs"], 1)

    def test_unknown_node_refused(self):
        code, _ = get("%s/next?node=nope&wait=0" % self.url)
        self.assertEqual(code, 404)


if __name__ == "__main__":
    unittest.main()
