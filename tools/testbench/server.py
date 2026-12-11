#!/usr/bin/env python3
"""sir-otto test bench: a local web page for testing a controller together.

Shows the controller's layout moving live (from aseqdump), what the mapping did
(the mapping's lines in Mixxx's log), and the current test questions with answer
buttons. Answers and events are saved in the data folder for whoever runs the test.

Standard library only. Run:
  python3 server.py --data DIR [--port 8765] [--log ~/.mixxx/mixxx.log] [--device "Rane ONE"]
Then open http://localhost:8765 on the same computer.
DIR/questions.json holds the test (see README.md); answers go to DIR/answers.json,
everything seen to DIR/events.jsonl.
"""
import argparse
import json
import os
import queue
import re
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
clients = []
clients_lock = threading.Lock()
answers_lock = threading.Lock()
ARGS = None


def publish(ev):
    ev["t"] = round(time.time(), 3)
    line = json.dumps(ev)
    with open(os.path.join(ARGS.data, "events.jsonl"), "a") as f:
        f.write(line + "\n")
    with clients_lock:
        for q in clients:
            try:
                q.put_nowait(line)
            except queue.Full:
                pass


def find_client(name):
    out = subprocess.run(["aconnect", "-l"], capture_output=True, text=True).stdout
    for m in re.finditer(r"client (\d+): '([^']*)'", out):
        if name.lower() in m.group(2).lower():
            return m.group(1)
    return None


MIDI_RE = re.compile(r"^\s*\d+:\d+\s+(Note on|Note off|Control change|Pitch bend|System exclusive)\s+(.*)$")


def midi_reader():
    last_platter = {}
    while True:
        client = find_client(ARGS.device)
        if not client:
            publish({"src": "bench", "text": "controller not found, retrying"})
            time.sleep(3)
            continue
        publish({"src": "bench", "text": f"listening to {ARGS.device} (client {client})"})
        p = subprocess.Popen(["stdbuf", "-oL", "aseqdump", "-p", f"{client}:0"],
                             stdout=subprocess.PIPE, text=True, bufsize=1)
        for line in p.stdout:
            m = MIDI_RE.match(line)
            if not m:
                continue
            kind, rest = m.group(1), m.group(2)
            if kind == "Pitch bend":
                continue                      # platter clock: too fast to show
            if kind == "System exclusive":
                publish({"src": "midi", "kind": "sysex", "raw": rest.strip()})
                continue
            nums = [int(x) for x in re.findall(r"-?\d+", rest)]
            ch = nums[0]
            if kind == "Control change":
                num, val = nums[1], nums[2]
                if num == 6 and ch < 2:       # platter encoder: 10 a second is enough
                    now = time.time()
                    if now - last_platter.get(ch, 0) < 0.1:
                        continue
                    last_platter[ch] = now
                publish({"src": "midi", "kind": "cc", "ch": ch, "num": num, "val": val})
            else:
                num = nums[1]
                val = nums[2] if len(nums) > 2 else 0
                on = kind == "Note on" and val > 0
                publish({"src": "midi", "kind": "note", "ch": ch, "num": num, "val": val, "on": on})
        p.wait()
        time.sleep(1)


SKIP = re.compile(r"pos report|follow \||RONE crossfader")


def log_reader():
    path = os.path.expanduser(ARGS.log)
    f = None
    inode = None
    while True:
        try:
            st = os.stat(path)
            if f is None or st.st_ino != inode:
                if f:
                    f.close()
                f = open(path, errors="replace")
                inode = st.st_ino
                f.seek(0, 2)
            line = f.readline()
            if not line:
                time.sleep(0.1)
                continue
            if "[Controller]" in line and ARGS.prefix in line and not SKIP.search(line):
                text = line.split("[Controller]", 1)[1].strip()
                publish({"src": "mixxx", "text": text})
        except FileNotFoundError:
            time.sleep(1)


def read_json(name, default):
    try:
        with open(os.path.join(ARGS.data, name)) as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return default


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                return self.send(200, f.read(), "text/html; charset=utf-8")
        if self.path == "/state":
            st = {"questions": read_json("questions.json", {"title": "No test loaded yet", "steps": []}),
                  "answers": read_json("answers.json", {})}
            return self.send(200, json.dumps(st), "application/json")
        if self.path == "/events":
            q = queue.Queue(maxsize=2000)
            with clients_lock:
                clients.append(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                while True:
                    try:
                        line = q.get(timeout=15)
                        self.wfile.write(f"data: {line}\n\n".encode())
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with clients_lock:
                    clients.remove(q)
            return
        self.send(404, "not found", "text/plain")

    def do_POST(self):
        if self.path != "/answer":
            return self.send(404, "not found", "text/plain")
        n = int(self.headers.get("Content-Length", "0"))
        if n > 20000:
            return self.send(413, "too big", "text/plain")
        try:
            a = json.loads(self.rfile.read(n))
            step = str(a["step"])[:64]
        except (ValueError, KeyError):
            return self.send(400, "bad answer", "text/plain")
        with answers_lock:
            answers = read_json("answers.json", {})
            entry = answers.get(step, {})
            for k in ("choice", "note"):
                if k in a:
                    entry[k] = str(a[k])[:2000]
            entry["t"] = time.strftime("%H:%M:%S")
            answers[step] = entry
            tmp = os.path.join(ARGS.data, "answers.json.tmp")
            with open(tmp, "w") as f:
                json.dump(answers, f, indent=1)
            os.replace(tmp, os.path.join(ARGS.data, "answers.json"))
        publish({"src": "answer", "step": step, **{k: entry.get(k) for k in ("choice", "note")}})
        self.send(200, json.dumps(entry), "application/json")


def main():
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--log", default="~/.mixxx/mixxx.log")
    ap.add_argument("--device", default="Rane ONE")
    ap.add_argument("--prefix", default="RONE")
    ARGS = ap.parse_args()
    os.makedirs(ARGS.data, exist_ok=True)
    threading.Thread(target=midi_reader, daemon=True).start()
    threading.Thread(target=log_reader, daemon=True).start()
    ThreadingHTTPServer((ARGS.bind, ARGS.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
