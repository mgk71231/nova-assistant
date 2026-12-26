# -*- coding: utf-8 -*-
"""노바 - 내 컴퓨터에서 도는 음성 비서. 추가 설치 없이 파이썬 기본 기능만 쓴다."""
import sys
if sys.version_info < (3, 8):
    sys.exit(input("파이썬이 너무 오래됐어요. python.org 에서 새로 설치해 주세요. 엔터를 누르면 닫혀요"))
import gzip, json, queue, re, secrets, socketserver, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import body, extra, info, live as talk, mate, mind, pc, web
from base import HERE, VERSION, WIN, Oops, conf, fetch, note, public_conf, save_conf, store, warm

TOKEN = secrets.token_urlsafe(24)
live = {"ping": time.time(), "calls": 0}
CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://www.youtube.com; style-src 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src data: https://i.ytimg.com; frame-src https://www.youtube.com; connect-src 'self'; media-src 'self' blob:; base-uri 'none'; form-action 'none'")


def called():
    """Ctrl+Alt+N: 일하는 중이면 멈추고, 아니면 부른다"""
    if mind.BUSY.locked():
        mind.STOP[0] = True
    live.update(calls=live["calls"] + 1)


def panel():
    """화면 양옆에 띄울 날씨·뉴스"""
    r = {"weather": None, "news": []}
    try:
        r["weather"] = info.weather(conf()["city"])
    except Oops:
        pass
    try:
        r["news"] = info.news()
    except Oops:
        pass
    return r


def tick():
    s = store()
    b = body.stats()
    return {**b, "tip": mate.finished() or mate.tip(b, mind.BUSY.locked()), "mission": mate.MISSION["say"], "ui": [mind.UI_LATER.pop(0) for _ in mind.UI_LATER[:]], "exam": mind.exam, "todos": s["todos"][:8], "todoN": len(s["todos"]), "alarms": s["alarms"][:4], "due": mind.due(), "calls": live["calls"], "now": time.time(), "voice": extra.voice, "ai": extra.ai}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = not WIN

    def server_bind(self):                             # 이름 찾기를 건너뛰어 바로 켜지게
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):   # 창을 닫을 때 생기는 끊김은 무시
        e = sys.exc_info()[1]
        if not isinstance(e, ConnectionError):
            note("server", type(e).__name__, e)


class H(BaseHTTPRequestHandler):
    timeout = 90

    def log_message(self, *a):
        pass

    def local(self):
        return self.headers.get("Host", "") == f"127.0.0.1:{self.server.server_port}"

    def out(self, code, data, kind="application/json"):
        b = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"),
                     ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "strict-origin-when-cross-origin")):
            self.send_header(k, v)
        if kind == "text/html":
            self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(b)

    def stream(self):
        """실시간 대화에서 생긴 일을 한 줄씩 화면으로 흘려보낸다"""
        x = talk.current()
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            while x:
                try:
                    e = x.q.get(timeout=5)
                except queue.Empty:
                    e = {}
                self.wfile.write(json.dumps(e, ensure_ascii=False).encode() + b"\n")
                self.wfile.flush()
                if "end" in e or not x.on and x.q.empty():
                    break
        except OSError:                                # 화면이 닫히면 대화도 끝낸다
            x.stop()

    def do_GET(self):
        if not self.local():
            return self.out(403, {})
        if self.path == "/":
            return self.out(200, (HERE / "ui.html").read_text("utf-8").replace("%%TOKEN%%", TOKEN).replace("%%V%%", VERSION).encode(), "text/html")
        if self.path == "/ui.js":
            return self.out(200, (HERE / "ui.js").read_bytes(), "text/javascript")
        if self.path == "/orb.js":
            return self.out(200, (HERE / "orb.js").read_bytes(), "text/javascript")
        if self.path == "/mic.js":
            return self.out(200, (HERE / "mic.js").read_bytes(), "text/javascript")
        if self.path == "/hand.js":
            return self.out(200, (HERE / "hand.js").read_bytes(), "text/javascript")
        m = re.fullmatch(r"/hand/(hands?_?[a-z_]*\.(js|wasm|data|binarypb|tflite))", self.path)
        if m:                                          # 손 인식 파일은 나눠 압축해 둔 것을 합쳐서 준다
            b = b"".join(p.read_bytes() for p in sorted((HERE / "hand").glob(m[1] + ".gz?")))
            return self.out(200, gzip.decompress(b), {"js": "text/javascript", "wasm": "application/wasm"}.get(m[2], "application/octet-stream")) if b else self.out(404, {})
        if self.path == "/nova-alive":
            return self.out(200, {"nova": True, "v": VERSION})
        self.out(404, {})

    def do_POST(self):
        if not self.local() or not secrets.compare_digest(self.headers.get("X-Nova", "").encode("latin-1", "replace"), TOKEN.encode()):
            return self.out(403, {})
        if self.path == "/api/live/audio":
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            x = talk.current()
            b = self.rfile.read(n) if 0 < n <= 200_000 else b""
            live["ping"] = time.time()
            if x:
                x.audio(b[:len(b) // 2 * 2])
            return self.out(200, {"on": bool(x and x.on)})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            d = json.loads(self.rfile.read(n)) if 0 < n < 100_000 else {}
            if not isinstance(d, dict):
                raise ValueError
        except ValueError:
            return self.out(400, {})
        live["ping"] = time.time()
        p = self.path
        try:
            if p == "/api/say":
                return self.out(200, mind.handle(d.get("text") or "", d.get("alts") if isinstance(d.get("alts"), list) else (), d.get("ctx")))
            if p == "/api/voice":
                c = conf()
                name = d["voice"] if d.get("voice") in extra.VOICES else c["nvoice"]
                return self.out(200, extra.speak(str(d.get("text") or ""), name, c["rate"]), "audio/wav")
            if p == "/api/setup":
                {"voice": extra.install_voice, "ai": extra.install_ai}.get(d.get("what"), lambda: None)()
                return self.out(200, {})
            if p == "/api/warm":
                threading.Thread(target=warm, daemon=True).start()
                return self.out(200, {})
            if p == "/api/took":                       # 답이 나온 뒤 소리가 날 때까지 걸린 시간을 기록한다
                note("걸린 시간", *[f"{k} {str(d.get(k))[:8]}" for k in ("hear", "think", "ms", "how")], extra.voice["state"])
                return self.out(200, {})
            if p == "/api/live/start":
                talk.begin(d.get("ctx"))
                return self.out(200, {"ok": True})
            if p == "/api/live/events":
                return self.stream()
            if p in ("/api/live/stop", "/api/live/text"):
                x = talk.current()
                if x:
                    x.stop() if p.endswith("stop") else x.text(str(d.get("text") or ""))
                return self.out(200, {})
            if p == "/api/check":
                mind.check(lambda: talk.probe() + ". 목소리: " + extra.probe())
                return self.out(200, {})
            if p == "/api/tick":
                return self.out(200, tick())
            if p == "/api/panel":
                return self.out(200, panel())
            if p == "/api/settings":
                save_conf(d)
                mind.REST.clear()
            if p in ("/api/settings", "/api/state"):
                return self.out(200, {**public_conf(), "brain": mind.brain(), "chrome": bool(body.find_chrome())})
            if p == "/api/done":
                return self.out(200, {"say": mind.done_todo(str(d.get("id") or ""))})
            if p == "/api/watch" and re.fullmatch(r"[\w-]{11}", str(d.get("id"))):
                note("embed blocked", d["id"], d.get("code"))
                if web.tab():
                    web.play_id(d["id"])
                else:
                    body.nova_window("https://www.youtube.com/watch?v=" + d["id"])
                return self.out(200, {})
            if p == "/api/prog":
                return self.out(200, mind.PROG)
            if p == "/api/hand":
                pc.hand(d.get("l") if isinstance(d.get("l"), list) else [])
                return self.out(200, {})
            if p == "/api/stop":
                mind.STOP[0] = True
                return self.out(200, {})
            if p == "/api/duck":
                web.duck(d.get("on") is True)
                return self.out(200, {})
            if p == "/api/shortcut":
                return self.out(200, {"say": body.shortcut(HERE / "NOVA.bat", HERE / "nova.ico")})
        except Oops as e:
            return self.out(503 if p == "/api/voice" else 200, {"say": str(e), "error": True, "ui": []})
        except ConnectionError:
            return None
        except Exception as e:
            note("api", p, type(e).__name__, e)
            return self.out(500, {})
        self.out(404, {})


def main():
    if not (HERE / "ui.html").exists():
        return input("압축을 먼저 풀어 주세요. 엔터를 누르면 닫혀요")
    srv = None
    for port in range(8765, 8775):
        try:
            a = json.loads(fetch(f"http://127.0.0.1:{port}/nova-alive", timeout=.6))
        except (OSError, ValueError):
            a = {}
        if isinstance(a, dict) and a.get("nova"):
            if a.get("v") == VERSION:
                print("노바가 이미 켜져 있어서 창만 다시 열게요.")
                body.nova_window(f"http://127.0.0.1:{port}/", True)
                return
            print("예전 노바가 아직 켜져 있어요. 노바 창과 검은 창을 모두 닫고 다시 실행해 주세요.")
            return input("엔터를 누르면 닫혀요")
        try:
            srv = Server(("127.0.0.1", port), H)
            break
        except OSError:
            continue
    if not srv:
        print("노바가 쓸 통로를 못 찾았어요. 컴퓨터를 다시 켜고 실행해 주세요.")
        return input("엔터를 누르면 닫혀요")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    extra.boot()
    threading.Thread(target=web.keeper, daemon=True).start()
    if WIN:
        threading.Thread(target=body.load_apps, daemon=True).start()
        threading.Thread(target=body.hotkey, args=(called,), daemon=True).start()
    if not body.find_chrome():
        print("크롬을 못 찾았어요. 말로 하는 기능은 크롬에서만 돼요. google.com/chrome 에서 설치해 주세요.")
    print(f"노바 v{VERSION} 켜졌어요. 이 창은 작게 내려 두세요. 노바 창을 닫으면 이 창도 꺼져요.")
    t, p = time.time(), body.nova_window(f"http://127.0.0.1:{srv.server_port}/", True)
    seen, miss = live["ping"], 0
    while miss < 100:                                  # 화면 신호가 5분 끊기면 끈다 (잠자기 시간은 세지 않음)
        time.sleep(3)
        seen, miss = live["ping"], 0 if live["ping"] != seen else miss + 1
        if p and p.poll() is not None:                 # 노바 창이 닫힘
            if time.time() - t > 10:
                return
            p = None                                   # 크롬이 이미 켜져 있어서 창만 넘겨준 경우


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as e:
        note("main", type(e).__name__, e)
        print("노바를 켜지 못했어요:", type(e).__name__, e)
        input("엔터를 누르면 닫혀요")
