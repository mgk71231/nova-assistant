# -*- coding: utf-8 -*-
"""노바가 연 유튜브 창 안을 보고 누르기. 노바 전용 크롬에만 닿고, 평소 쓰는 크롬은 건드리지 않는다"""
import base64, json, os, re, socket, ssl, struct, threading, time, urllib.parse
import body
from base import DATA, HERE, WIN, Oops, fetch, josa, note


class Closed(Exception):
    def __init__(self, code=0, why=""):
        super().__init__(f"{code} {why}")
        self.code, self.why = code, why


class WS:
    """아주 작은 웹소켓 손님 (파이썬 기본 기능만)"""

    def __init__(self, host, port, path, tls=True, wait=40):
        s = socket.create_connection((host, port), 8)
        try:
            if tls:
                s = ssl.create_default_context().wrap_socket(s, server_hostname=host)
            k = base64.b64encode(os.urandom(16)).decode()
            s.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Key: {k}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            self.f = s.makefile("rb")
            line = self.f.readline(2000).decode("latin-1")
            while self.f.readline(8000) not in (b"\r\n", b"\n", b""):
                pass
            code = int((line.split() + ["0", "0"])[1])
            if code != 101:
                raise Closed(code, "handshake")
        except BaseException:
            s.close()
            raise
        s.settimeout(wait)
        self.s, self.lock, self.dead = s, threading.Lock(), False

    def frame(self, op, b):
        n, m = len(b), os.urandom(4)
        h = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n)) + m
        x = (int.from_bytes(b, "big") ^ int.from_bytes((m * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""
        with self.lock:
            self.s.sendall(h + x)

    def send(self, d):
        self.frame(1, json.dumps(d, ensure_ascii=False).encode())

    def take(self, n):
        b = self.f.read(n)
        if b is None or len(b) < n:
            raise Closed(1006, "eof")
        return b

    def recv(self):
        out = b""
        while True:
            a, c = self.take(2)
            n = c & 127
            n = struct.unpack(">H", self.take(2))[0] if n == 126 else struct.unpack(">Q", self.take(8))[0] if n == 127 else n
            if n > 16_000_000:
                raise Closed(1009, "too big")
            m = self.take(4) if c & 128 else b""
            b = self.take(n)
            if m:
                b = bytes(v ^ m[i % 4] for i, v in enumerate(b))
            op = a & 15
            if op == 8:
                raise Closed(struct.unpack(">H", b[:2])[0] if len(b) > 1 else 1005, b[2:].decode("utf-8", "replace"))
            if op == 9:
                self.frame(10, b)
            elif op in (0, 1, 2):
                out += b
                if a & 128:
                    return json.loads(out)

    def close(self):
        self.dead = True
        try:
            self.frame(8, struct.pack(">H", 1000))
        except (OSError, ValueError):
            pass
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.s.close()


# ---------- 노바 전용 크롬과 이야기하기 ----------
PORT = [0]
LOCK = threading.RLock()
SEEN = [0.0]                                           # 유튜브 창이 마지막으로 보인 때


def _get(port, path, method=None):
    return json.loads(fetch(f"http://127.0.0.1:{port}{path}", b"" if method == "PUT" else None, timeout=.8))


def alive(port):
    try:
        return bool(port) and "Browser" in _get(port, "/json/version")
    except (OSError, ValueError, TypeError):
        return False


def port():
    """창을 열 때 쓸 통로 번호. 이미 켜진 노바 크롬이 있으면 그 번호를 그대로 쓴다"""
    with LOCK:
        f = DATA / "chrome-port"
        if not PORT[0]:
            try:
                PORT[0] = int(f.read_text())
            except (OSError, ValueError):
                pass
        if PORT[0] and alive(PORT[0]):
            return PORT[0]
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            PORT[0] = s.getsockname()[1]
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            f.write_text(str(PORT[0]))
        except OSError as e:
            note("chrome port", e)
        return PORT[0]


YT = re.compile(r"https://(www\.|m\.)?youtube\.com(/|$)")


def tab():
    """지금 열려 있는 유튜브 창 (가장 최근 것). 없으면 None"""
    if not PORT[0]:
        return None
    try:
        for t in _get(PORT[0], "/json/list"):
            if t.get("type") == "page" and YT.match(t.get("url", "")) and t.get("webSocketDebuggerUrl"):
                SEEN[0] = time.time()
                return t
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return None


class Page:
    def __init__(self, t):
        self.id, self.n = t["id"], 0
        self.ws = WS("127.0.0.1", PORT[0], urllib.parse.urlparse(t["webSocketDebuggerUrl"]).path, False, 6)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        try:
            self.ws.close()
        except OSError:
            pass

    def call(self, method, **p):
        self.n += 1
        self.ws.send({"id": self.n, "method": method, "params": p})
        while True:
            m = self.ws.recv()
            if m.get("id") == self.n:
                if "error" in m:
                    raise ValueError(str(m["error"])[:200])
                return m.get("result") or {}

    def js(self, code):
        r = self.call("Runtime.evaluate", expression=code, returnByValue=True, userGesture=True)
        if "exceptionDetails" in r:
            raise ValueError(str(r["exceptionDetails"].get("exception", {}).get("description"))[:200])
        return r.get("result", {}).get("value")

    def nova(self, code):
        """화면이 바뀌어도 늘 도우미를 먼저 넣고 부른다"""
        self.js(SCRIPT)
        return self.js("__nova." + code)

    def click(self, x, y):
        for k in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.call("Input.dispatchMouseEvent", type=k, x=x, y=y, button="none" if k == "mouseMoved" else "left", clickCount=0 if k == "mouseMoved" else 1)

    def go(self, url):
        self.call("Page.navigate", url=url)

    def until(self, code, sec, ok=bool):
        """잠깐씩 다시 보며 기다린다. 화면이 바뀌는 순간의 오류는 넘긴다"""
        end, v = time.time() + sec, None
        while True:
            try:
                v = self.nova(code)
                if ok(v):
                    return v
            except ValueError:
                pass
            if time.time() > end:
                return v
            time.sleep(.15)


SCRIPT = (HERE / "yt.js").read_text(encoding="utf-8")
GONE = "유튜브 창과 연결이 끊겼어요. 다시 한 번 말해 주세요"


def use(f):
    """유튜브 창을 하나 잡아 일을 시킨다"""
    def run(*a):
        t = tab()
        if not t:
            raise Oops("노바가 연 유튜브 창이 없어요. 먼저 유튜브 열어줘라고 해 주세요")
        try:
            with LOCK, Page(t) as p:
                return f(p, *a)
        except (OSError, Closed, ValueError, KeyError) as e:
            note("web", f.__name__, type(e).__name__, e)
            raise Oops(GONE)
    return run


def show(p):
    p.call("Page.bringToFront")
    if WIN:
        try:
            h = body.yt_windows()
            if h:
                body.front(h[0])
        except (OSError, Oops):
            pass


def in_front():
    """노바 화면을 빼고 맨 앞 창이 유튜브 창인가"""
    if not tab():
        return False
    if not WIN:
        return True
    ws = body.windows()
    return bool(ws) and ws[0][0] in body.yt_windows()


def count(p, sec=4):
    v = p.until("see()", sec, lambda v: v and len(v) > 1)
    return v or []


@use
def _to(p, url):
    p.go(url)
    show(p)
    time.sleep(.3)
    return count(p, 5)


def open_home():
    """-> 말할 내용"""
    url = "https://www.youtube.com/"
    if tab():
        v = _to(url)
    else:
        body.nova_window(url)
        end = time.time() + 5
        while not tab() and time.time() < end and PORT[0]:
            time.sleep(.2)
        if not tab():
            return "유튜브 열었어요. 뭘 틀까요?"
        v = use(count)()
    if v:
        return "유튜브 열었어요. 몇 번 틀까요?"
    v = _to("https://www.youtube.com/results?search_query=" + urllib.parse.quote("인기 영상"))      # 로그인 전에는 첫 화면이 비어 있다
    return "유튜브 열었어요. 로그인 전이라 추천이 비어 있어서 " + ("인기 영상을 띄웠어요. 몇 번 틀까요?" if v else "찾을 걸 말씀해 주시면 틀어 드릴게요")


def search(q):
    v = _to("https://www.youtube.com/results?search_query=" + urllib.parse.quote(q))
    return f"{q} 찾았어요. " + ("몇 번 틀까요?" if v else "화면이 뜨면 번호로 말씀해 주세요")


def short(t):
    """읽어 줄 제목: 기호를 빼고 앞부분만"""
    t = re.sub(r"[^\w\s가-힣,.!?%&'-]|_", " ", re.sub(r"[\[(【].*?[\])】]", " ", t) if len(re.sub(r"[\[(【].*?[\])】]", "", t).strip()) > 3 else t)
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) < 27 else t[:26].rsplit(" ", 1)[0]


def playing(p, vid):
    """진짜로 재생되는지 확인하고, 멈춰 있으면 한 번 눌러 준다"""
    s = p.until("now()", 4, lambda s: s and s["id"] == vid and s["play"])
    if s and s["id"] == vid and not s["play"]:
        p.nova("play('resume')")
        s = p.until("now()", 3, lambda s: s and s["play"])
    return bool(s and s["id"] == vid and s["play"])


def watch(p, vid):
    p.go("https://www.youtube.com/watch?v=" + vid)
    show(p)
    return playing(p, vid)


@use
def play_id(p, vid):
    return watch(p, vid)


def same(a):
    return re.sub(r"[^\w가-힣]", "", a).lower()


def choose(v, x):
    """'3', '마지막', '2줄 1', '쇼츠 2', 제목 일부 -> 영상 하나"""
    x = x.strip()
    m = re.fullmatch(r"(\d+) ?줄 ?(\d+)?", x)
    if m:
        r = [k for k in v if k["row"] == int(m[1])]
        n = int(m[2] or 1)
        if len(r) < n or n < 1:
            raise Oops("그 줄에는 그만큼 영상이 없어요")
        return r[n - 1]
    if re.search(r"쇼츠", x):
        v = [k for k in v if k["short"]]
        x = re.sub(r"\D", "", x) or "1"
        if not v:
            raise Oops("지금 화면에는 쇼츠가 없어요")
        if not x.isdigit() or not 0 < int(x) <= len(v):
            raise Oops(f"지금 화면에 쇼츠는 {len(v)}개 있어요")
        return v[int(x) - 1]
    if x in ("마지막", "last", "-1"):
        return v[-1]
    m = re.fullmatch(r"(\d+) ?(번|번째)?", x)
    if m:
        n = int(m[1])
        if not 0 < n <= len(v):
            raise Oops(f"지금 화면에는 {len(v)}번까지 있어요. 더 보려면 아래로 내려줘라고 해 주세요")
        return v[n - 1]
    w = [same(s) for s in x.split() if len(same(s)) > 1] or [same(x)]
    best = max(v, key=lambda k: sum(s in same(k["title"]) for s in w))
    hit = sum(s in same(best["title"]) for s in w)
    if not w[0] or hit * 2 < len(w) or not hit:
        raise Oops(f"지금 화면에서 {x} 영상을 못 찾았어요. 영상에 붙은 번호로 말씀해 주세요")
    return best


@use
def pick(p, x):
    p.nova("play('small')")
    v = count(p, 3)
    if not v:
        v = p.nova("see()") or []
    if not v:
        raise Oops("지금 화면에 고를 영상이 안 보여요. 찾을 걸 말씀해 주시거나 아래로 내려줘라고 해 주세요")
    k = choose(v, x)
    show(p)
    p.click(k["x"], k["y"])
    s = p.until("now()", 2.5, lambda s: s and s["id"] == k["id"])
    ok = playing(p, k["id"]) if s and s["id"] == k["id"] else watch(p, k["id"])     # 눌러도 안 넘어가면 주소로 바로 간다
    t = short(k["title"])
    return f"{t} 틀었어요" if ok else f"{t} 열었어요. 재생이 안 되면 다시 틀어줘라고 해 주세요"


SAY = {"pause": "멈췄어요", "resume": "이어서 틀게요", "next": "다음 거 틀게요", "prev": "이전 거로 갈게요", "full": "크게 볼게요", "small": "원래 크기로 돌렸어요", "restart": "처음부터 틀게요", "captions": "자막 단추를 눌렀어요"}


def said(x):
    """재생 명령에 대한 대답. 모르는 명령이면 None"""
    m = re.fullmatch(r"([+-])(\d+)", x)
    if m:
        n = int(m[2])
        return (f"{n // 60}분 " if n > 59 else "").strip() + (f" {n % 60}초" if n > 59 and n % 60 else f"{n}초" if n < 60 else "") + (" 앞으로 갔어요" if m[1] == "+" else " 뒤로 갔어요")
    m = re.fullmatch(r"(\d(?:\.\d+)?)x", x)
    return (f"{m[1]}배속으로 틀게요" if m[1] not in ("1", "1.0") else "원래 속도로 틀게요") if m else SAY.get(x)


@use
def player(p, x):
    if x == "skip":
        r = p.nova("skip()")
        if isinstance(r, dict):
            show(p)
            p.click(r["x"], r["y"])
            return "광고 넘겼어요"
        raise Oops("아직 건너뛰기 단추가 안 나왔어요. 몇 초 뒤에 다시 말씀해 주세요" if r == "wait" else "지금은 넘길 광고가 없어요")
    say = said(x)
    if not say:
        raise Oops("그 재생 명령은 몰라요")
    if x == "full":
        show(p)
    r = p.nova(f"play({json.dumps(x)})")
    if r == "ad":
        raise Oops("지금은 광고라서 못 옮겨요. 광고 넘겨줘라고 해 보세요")
    if not r:
        raise Oops("지금 틀고 있는 영상이 없어요")
    return say


@use
def move(p, k):
    show(p)
    if k in ("back", "forward"):
        p.js("history.%s()" % k)
        time.sleep(.5)
        count(p, 3)
    elif k == "reload":
        p.call("Page.reload")
        time.sleep(.5)
        count(p, 4)
    elif not p.nova(f"move({json.dumps(k)})"):
        return "더 갈 데가 없어요"
    return "네"


# 돈이 나가거나, 되돌릴 수 없거나, 남에게 보이는 단추는 대신 누르지 않는다
NOPE = re.compile(r"결제|구매|구입|주문|송금|후원|가입|멤버십|삭제|지우기|탈퇴|보내기|전송|게시|업로드|댓글|신고|동의|좋아요|싫어요|구독 ?(중|취소)|^구독|로그아웃|buy|pay|purchase|join|delete|remove|send|post|upload|report|subscribe|agree|like|sign ?out", re.I)


PLACES = {"홈": "/", "첫화면": "/", "메인": "/", "쇼츠": "/shorts", "구독": "/feed/subscriptions", "구독목록": "/feed/subscriptions", "시청기록": "/feed/history", "기록": "/feed/history"}


def press(x):
    u = PLACES.get(re.sub(r"\s", "", x))
    if not u:
        return _press(x)
    if tab():
        _to("https://www.youtube.com" + u)
    else:
        body.nova_window("https://www.youtube.com" + u)
    return f"{x} 화면으로 갔어요"


@use
def _press(p, x):
    x = re.sub(r" ?(탭|버튼|단추|메뉴)$", "", x) or x
    if NOPE.search(x):
        raise Oops(f"{josa(x, '은', '는')} 제가 대신 누르지 않아요. 직접 눌러 주세요")
    k = p.nova(f"find({json.dumps(x)})")
    if not k:
        raise Oops(f"지금 화면에서 {josa(x, '을', '를')} 못 찾았어요")
    if NOPE.search(k["label"]):
        raise Oops("그 단추는 제가 대신 누르지 않아요. 직접 눌러 주세요")
    show(p)
    p.click(k["x"], k["y"])
    time.sleep(.4)
    return f"{x} 눌렀어요"


def close():
    """유튜브 창 닫기 -> 닫았는지"""
    n = 0
    while n < 6:
        t = tab()
        if not t:
            break
        try:
            fetch(f"http://127.0.0.1:{PORT[0]}/json/close/{t['id']}", timeout=1)
        except (OSError, ValueError):
            break
        n += 1
        time.sleep(.15)
    return n > 0


def duck(on):
    if time.time() - SEEN[0] > 8 and on:               # 유튜브 창이 없을 땐 아무것도 안 한다
        return
    t = tab()
    if t:
        try:
            with LOCK, Page(t) as p:
                p.nova(f"duck({'true' if on else 'false'})")
        except (OSError, Closed, ValueError):
            pass


def context():
    """AI에게 알려 줄 지금 유튜브 창 모습"""
    if time.time() - SEEN[0] > 8:
        return {}
    t = tab()
    if not t:
        return {}
    try:
        with LOCK, Page(t) as p:
            s, v = p.nova("now()"), p.nova("see()")
        return {"now": s["title"] if s["on"] else "", "list": [k["title"][:50] for k in v[:12]]}
    except (OSError, Closed, ValueError, KeyError, TypeError):
        return {}


def keeper():
    """유튜브 창이 열려 있는 동안 번호표가 늘 붙어 있게 한다"""
    while True:
        time.sleep(1.2)
        t = tab()
        if t:
            try:
                with LOCK, Page(t) as p:
                    p.js(SCRIPT)
            except (OSError, Closed, ValueError):
                pass
