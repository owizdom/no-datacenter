"""Node: runs on each laptop. Dials out to the relay, answers jobs with the local model.

The local model is any OpenAI-compatible server: Ollama (http://127.0.0.1:11434)
or llama.cpp's llama-server (http://127.0.0.1:8081). Standard library only.
"""
import argparse
import json
import platform
import threading
import time
import urllib.error
import urllib.request

BENCH_PROMPT = [{"role": "user", "content": "Write three sentences about Accra."}]


def _post(url, payload, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def chat(backend_url, model, messages, max_tokens):
    """One chat completion. Returns (text, completion_tokens, seconds)."""
    t0 = time.time()
    r = _post(backend_url.rstrip("/") + "/v1/chat/completions",
              {"model": model, "messages": messages, "max_tokens": max_tokens,
               "temperature": 0, "seed": 0, "stream": False})
    dt = time.time() - t0
    text = r["choices"][0]["message"]["content"] or ""
    toks = int((r.get("usage") or {}).get("completion_tokens") or max(1, len(text.split())))
    return text, toks, dt


def hw_label():
    return "%s %s" % (platform.system(), platform.machine())


def join(relay_url, name):
    return _post(relay_url.rstrip("/") + "/join", {"name": name, "hw": hw_label()}, timeout=15)["node_id"]


def bench(relay_url, backend_url, model, name, node_id=None):
    """Measure tokens per second on one fixed prompt and report it."""
    chat(backend_url, model, BENCH_PROMPT, 8)  # warm-up loads the model
    _, toks, dt = chat(backend_url, model, BENCH_PROMPT, 128)
    tok_s = toks / dt if dt > 0 else 0.0
    nid = node_id or join(relay_url, name)
    _post(relay_url.rstrip("/") + "/bench", {"node": nid, "tok_s": round(tok_s, 2)}, timeout=15)
    return tok_s


def run_node(relay_url, backend_url, model, name, stop=None, wait_s=20.0, bench_first=False):
    stop = stop or threading.Event()
    base = relay_url.rstrip("/")
    nid = None
    while not stop.is_set():
        try:
            if nid is None:
                nid = join(base, name)
                print("joined as %s (%s)" % (nid, name), flush=True)
                if bench_first:
                    tok_s = bench(base, backend_url, model, name, node_id=nid)
                    print("measured %.1f tokens per second" % tok_s, flush=True)
            req = urllib.request.Request("%s/next?node=%s&wait=%s" % (base, nid, wait_s))
            with urllib.request.urlopen(req, timeout=wait_s + 15) as r:
                if r.status == 204:
                    continue
                job = json.loads(r.read())
            try:
                text, toks, dt = chat(backend_url, model, job["messages"], job["max_tokens"])
            except (urllib.error.URLError, KeyError, ValueError) as e:
                print("model error on %s: %s" % (job["job_id"], e), flush=True)
                continue  # lease expires and the job goes to another laptop
            try:
                _post(base + "/result", {"node": nid, "job_id": job["job_id"], "lease": job["lease"],
                                         "text": text, "completion_tokens": toks, "seconds": dt}, timeout=15)
                print("served %s: %d tokens in %.1fs" % (job["job_id"], toks, dt), flush=True)
            except urllib.error.HTTPError as e:
                if e.code == 409:
                    print("too late for %s, another laptop has it" % job["job_id"], flush=True)
                else:
                    raise
        except urllib.error.HTTPError as e:
            if e.code == 404:
                nid = None  # relay restarted: join again
            else:
                time.sleep(1)
        except (urllib.error.URLError, OSError, ValueError) as e:
            print("relay unreachable (%s), retrying" % e, flush=True)
            stop.wait(2)


def main():
    ap = argparse.ArgumentParser(description="Serve the room from this laptop.")
    ap.add_argument("--relay", required=True, help="e.g. http://192.168.1.10:8080")
    ap.add_argument("--backend", default="http://127.0.0.1:11434", help="local model server")
    ap.add_argument("--model", default="smollm2:135m")
    ap.add_argument("--name", default=platform.node()[:20] or "laptop")
    ap.add_argument("--bench", action="store_true", help="measure and report, then exit")
    ap.add_argument("--no-bench", action="store_true", help="serve without measuring first")
    a = ap.parse_args()
    if a.bench:
        print("%.1f tokens per second" % bench(a.relay, a.backend, a.model, a.name))
        return
    try:
        run_node(a.relay, a.backend, a.model, a.name, bench_first=not a.no_bench)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
