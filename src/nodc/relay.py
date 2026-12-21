"""Relay: laptops dial out, take jobs, post answers. Standard library only.

Each job has one lease at a time. An expired lease goes back on the queue.
A result is accepted only for the job's current, unexpired lease, so every
job ends with exactly one answer.
"""
import argparse
import json
import os
import threading
import time
import uuid
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BOARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "board.html")


class Relay:
    def __init__(self, lease_s=60.0, price_out_per_mtok=0.0, price_in_per_mtok=0.0, price_label=""):
        self.lease_s = lease_s
        self.price_out = price_out_per_mtok
        self.price_in = price_in_per_mtok
        self.price_label = price_label
        self.cv = threading.Condition()
        self.nodes = {}      # node_id -> stats
        self.jobs = {}       # job_id -> job dict
        self.queue = deque() # job ids waiting
        self.batches = {}    # batch_id -> list of job ids
        self.started = time.time()

    # nodes
    def join(self, name, hw):
        nid = uuid.uuid4().hex[:8]
        with self.cv:
            self.nodes[nid] = {"node_id": nid, "name": str(name)[:40], "hw": str(hw)[:80],
                               "tokens": 0, "jobs": 0, "busy_s": 0.0, "tok_s_bench": None,
                               "last_seen": time.time()}
        return nid

    def _requeue_expired(self):
        now = time.time()
        for j in self.jobs.values():
            if j["state"] == "leased" and now > j["deadline"]:
                j["state"], j["lease"], j["node"] = "queued", None, None
                self.queue.appendleft(j["id"])
                self.cv.notify_all()

    def next_job(self, nid, wait_s):
        end = time.time() + max(0.0, min(wait_s, 30.0))
        with self.cv:
            if nid not in self.nodes:
                raise KeyError(nid)
            while True:
                self.nodes[nid]["last_seen"] = time.time()
                self._requeue_expired()
                while self.queue:
                    j = self.jobs[self.queue.popleft()]
                    if j["state"] != "queued":
                        continue
                    j["state"], j["node"] = "leased", nid
                    j["lease"] = uuid.uuid4().hex
                    j["deadline"] = time.time() + self.lease_s
                    return {"job_id": j["id"], "qid": j["qid"], "lease": j["lease"], "messages": j["messages"],
                            "max_tokens": j["max_tokens"]}
                left = end - time.time()
                if left <= 0:
                    return None
                # wake early enough to notice expiring leases
                self.cv.wait(min(left, 0.1))

    def result(self, nid, job_id, lease, text, completion_tokens, seconds):
        with self.cv:
            if nid not in self.nodes:
                return False, "unknown node"
            self._requeue_expired()
            j = self.jobs.get(job_id)
            if j is None or j["state"] != "leased" or j["lease"] != lease or j["node"] != nid:
                return False, "lease not current"
            j["state"], j["text"] = "done", str(text)
            n = self.nodes[nid]
            n["tokens"] += max(0, int(completion_tokens))
            n["jobs"] += 1
            n["busy_s"] += max(0.0, float(seconds))
            n["last_seen"] = time.time()
            self.cv.notify_all()
            return True, ""

    def bench(self, nid, tok_s):
        with self.cv:
            if nid not in self.nodes:
                return False
            self.nodes[nid]["tok_s_bench"] = float(tok_s)
            self.nodes[nid]["last_seen"] = time.time()
            return True

    # batches
    def submit(self, jobs):
        """Queue a batch. Question ids need only be unique inside the batch."""
        bid = uuid.uuid4().hex[:8]
        qids = [str(spec["id"]) for spec in jobs]
        if len(set(qids)) != len(qids):
            raise ValueError("duplicate question id in batch")
        built = [{"id": "%s:%s" % (bid, q), "qid": q, "messages": spec["messages"],
                  "max_tokens": int(spec.get("max_tokens", 64)), "state": "queued",
                  "lease": None, "node": None, "deadline": 0.0, "text": None}
                 for q, spec in zip(qids, jobs)]
        with self.cv:
            for j in built:
                self.jobs[j["id"]] = j
                self.queue.append(j["id"])
            self.batches[bid] = [j["id"] for j in built]
            self.cv.notify_all()
        return bid

    def batch_status(self, bid):
        with self.cv:
            self._requeue_expired()
            ids = self.batches[bid]
            results = {self.jobs[i]["qid"]: self.jobs[i]["text"]
                       for i in ids if self.jobs[i]["state"] == "done"}
            return {"done": len(results), "total": len(ids), "results": results}

    def stats(self):
        with self.cv:
            now = time.time()
            nodes = []
            for n in self.nodes.values():
                d = dict(n)
                d["live"] = now - n["last_seen"] < max(10.0, 2 * self.lease_s)
                d["tok_s_served"] = (n["tokens"] / n["busy_s"]) if n["busy_s"] > 0 else None
                nodes.append(d)
            total = sum(n["tokens"] for n in nodes)
            return {"nodes": nodes, "total_tokens": total,
                    "jobs_done": sum(n["jobs"] for n in nodes),
                    "jobs_waiting": sum(1 for j in self.jobs.values() if j["state"] != "done"),
                    "bench_total_tok_s": sum(n["tok_s_bench"] or 0 for n in nodes if n["live"]),
                    "cost_usd": total * self.price_out / 1e6,
                    "price": {"out_per_mtok": self.price_out, "label": self.price_label},
                    "uptime_s": now - self.started}


def _handler(relay):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj=None, ctype="application/json", raw=None):
            body = raw if raw is not None else json.dumps(obj if obj is not None else {}).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            n = int(self.headers.get("Content-Length", 0))
            if n > 50_000_000:
                raise ValueError("body too large")
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path == "/":
                with open(BOARD, "rb") as f:
                    return self._send(200, raw=f.read(), ctype="text/html; charset=utf-8")
            if u.path == "/stats":
                return self._send(200, relay.stats())
            if u.path == "/next":
                try:
                    j = relay.next_job(q.get("node", ""), float(q.get("wait", 20)))
                except KeyError:
                    return self._send(404, {"error": "unknown node, join first"})
                if j is None:
                    self.send_response(204)
                    self.end_headers()
                    return
                return self._send(200, j)
            if u.path == "/batch":
                try:
                    return self._send(200, relay.batch_status(q.get("id", "")))
                except KeyError:
                    return self._send(404, {"error": "unknown batch"})
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            try:
                b = self._body()
            except (ValueError, json.JSONDecodeError) as e:
                return self._send(400, {"error": str(e)})
            p = urlparse(self.path).path
            try:
                if p == "/join":
                    return self._send(200, {"node_id": relay.join(b.get("name", "laptop"), b.get("hw", ""))})
                if p == "/result":
                    ok, why = relay.result(b["node"], b["job_id"], b["lease"], b.get("text", ""),
                                           b.get("completion_tokens", 0), b.get("seconds", 0))
                    return self._send(200 if ok else 409, {"ok": ok, "error": why})
                if p == "/bench":
                    ok = relay.bench(b["node"], b["tok_s"])
                    return self._send(200 if ok else 404, {"ok": ok})
                if p == "/batch":
                    return self._send(200, {"batch_id": relay.submit(b["jobs"])})
            except (KeyError, TypeError, ValueError) as e:
                return self._send(400, {"error": "bad request: %s" % e})
            return self._send(404, {"error": "not found"})

    return H


def start(relay, host="0.0.0.0", port=8080):
    server = ThreadingHTTPServer((host, port), _handler(relay))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    h, p = server.server_address[:2]
    return server, "http://%s:%d" % ("127.0.0.1" if h in ("0.0.0.0", "") else h, p)


def main():
    ap = argparse.ArgumentParser(description="Room relay: laptops dial out here.")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--lease", type=float, default=60.0, help="seconds a node may hold a job")
    ap.add_argument("--prices", default=None, help="prices.json for the board's cost line")
    ap.add_argument("--price-model", default="gemma-4-26b")
    a = ap.parse_args()
    out, label = 0.0, ""
    if a.prices:
        with open(a.prices, encoding="utf-8") as f:
            pr = json.load(f)
        m = pr["models"][a.price_model]
        out = m["output_usd_per_mtok"]
        label = "%s on Darkbloom, $%.4f per 1M output tokens (read %s)" % (a.price_model, out, pr["read_on"])
    server, url = start(Relay(lease_s=a.lease, price_out_per_mtok=out, price_label=label), a.host, a.port)
    print("relay on port %d; board at http://<this machine>:%d/" % (a.port, a.port), flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
