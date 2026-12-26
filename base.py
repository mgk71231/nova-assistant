# -*- coding: utf-8 -*-
"""공통: 설정, 저장소, 기록, 인터넷"""
import http.client, io, json, os, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

VERSION = "15"
HERE = Path(__file__).resolve().parent
WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0
DATA = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "NovaAssistant"
DATA.mkdir(parents=True, exist_ok=True)
LOCK = threading.RLock()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
      "Accept-Language": "ko-KR,ko;q=0.9"}


DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 내 컴퓨터끼리는 프록시를 거치지 않게


class Oops(Exception):
    """사용자에게 그대로 말해 줄 오류"""


class Ask(Oops):
    """하기 전에 사용자에게 꼭 물어봐야 하는 일. go는 '응'이라고 했을 때 할 일"""

    def __init__(self, text, go):
        super().__init__(text)
        self.go = go


def note(*a):
    """문제가 생기면 같은 폴더의 nova-log.txt 에 남긴다 (키는 절대 남기지 않음)"""
    line = " ".join(str(x)[:300] for x in a)
    k = conf()["key"]
    if k:
        line = line.replace(k, "[키]")
    try:
        f = HERE / "nova-log.txt"
        if f.exists() and f.stat().st_size > 300_000:
            f.unlink()
        with open(f, "a", encoding="utf-8") as h:
            h.write(time.strftime("%m-%d %H:%M:%S ") + line.replace("\n", " ") + "\n")
    except OSError:
        pass


def _read(name, base):
    try:
        d = json.loads((DATA / name).read_text("utf-8"))
        if isinstance(d, dict):
            for k, v in d.items():
                if k not in base or isinstance(v, type(base[k])) or (isinstance(v, (int, float)) and isinstance(base[k], (int, float))):
                    base[k] = v
    except (OSError, ValueError):
        pass
    return base


def _write(name, d):
    tmp = DATA / (name + ".tmp")                       # 쓰다가 꺼져도 원래 파일은 안 깨진다
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, DATA / name)


def conf():
    c = _read("settings.json", {
        "name": "노바", "call": "", "city": "서울", "key": "", "voice": "", "rate": 1.05, "pitch": .95,
        "always": True, "eye": False, "tips": True, "talk": False, "wakes": [], "lvoice": "Achird", "neural": True, "nvoice": "X1",
        "routines": "작업 모드 = 캡컷 열어줘, 볼륨 30으로 해줘\n휴식 모드 = 유튜브에서 잔잔한 피아노 틀어줘, 볼륨 25로 해줘"})
    if "vset" not in c and c["nvoice"] == "M1":       # v4에서 넘어온 기본 목소리는 새 기본으로
        c["nvoice"] = "X1"
    return c


def public_conf():
    c = conf()
    c["hasKey"] = bool(c.pop("key"))
    return c


def save_conf(d):
    with LOCK:
        c = conf()
        for k, n in (("name", 10), ("call", 12), ("city", 20)):
            if isinstance(d.get(k), str) and (d[k].strip() or k == "call"):
                c[k] = d[k].strip()[:n]
        if isinstance(d.get("key"), str) and d["key"].strip():
            c["key"] = "".join(d["key"].split())[:300]
        if d.get("clearKey") is True:
            c["key"] = ""
        if isinstance(d.get("voice"), str):
            c["voice"] = d["voice"][:200]
        if isinstance(d.get("routines"), str):
            c["routines"] = d["routines"][:3000]
        for k, lo, hi in (("rate", .6, 1.6), ("pitch", .5, 1.5)):
            if isinstance(d.get(k), (int, float)) and not isinstance(d[k], bool):
                c[k] = max(lo, min(hi, d[k]))
        if isinstance(d.get("nvoice"), str) and len(d["nvoice"]) == 2 and (d["nvoice"][0] in "MF" and d["nvoice"][1] in "12345" or d["nvoice"] in ("X1", "X2", "X3")):
            c["nvoice"], c["vset"] = d["nvoice"], 5
        if d.get("lvoice") in ("Achird", "Algieba", "Umbriel", "Puck", "Charon", "Sulafat", "Leda", "Aoede"):
            c["lvoice"] = d["lvoice"]
        if isinstance(d.get("wakes"), list):          # 크롬이 내 발음을 듣는 방식 (발음 익히기)
            c["wakes"] = list(dict.fromkeys(w.strip()[:10] for w in d["wakes"] if isinstance(w, str) and 2 <= len(w.strip()) <= 10))[:12]
        for k in ("always", "eye", "neural", "tips", "talk"):
            if isinstance(d.get(k), bool):
                c[k] = d[k]
        _write("settings.json", c)


def store():
    return _read("store.json", {"todos": [], "alarms": [], "facts": [], "teach": {}})


def save_store(s):
    _write("store.json", s)


GOOGLE = "generativelanguage.googleapis.com"
_line, _line_lock = [None, 0.0], threading.Lock()


def warm():
    """구글 AI와 미리 연결해 둔다. 말이 끝난 뒤 연결하느라 기다리지 않게"""
    if urllib.request.getproxies() or not conf()["key"] or not _line_lock.acquire(blocking=False):
        return
    try:
        if _line[0] is None or time.time() - _line[1] > 50:
            c = http.client.HTTPSConnection(GOOGLE, timeout=6)
            c.connect()
            _line[:] = [c, time.time()]
    except (OSError, http.client.HTTPException):
        _line[0] = None
    finally:
        _line_lock.release()


def _kept(url, data, headers, timeout, limit):
    """열어 둔 연결로 보낸다. 쓸 수 없으면 None"""
    if urllib.request.getproxies() or not _line_lock.acquire(blocking=False):
        return None
    try:
        for fresh in (False, True):
            if fresh or _line[0] is None or time.time() - _line[1] > 50:
                _line[0] = http.client.HTTPSConnection(GOOGLE, timeout=timeout)
                fresh = True
            c = _line[0]
            try:
                if c.sock:
                    c.sock.settimeout(timeout)
                c.request("POST", url.split(GOOGLE, 1)[1], data, headers)
                r = c.getresponse()
                b = r.read(limit)
                _line[1] = time.time()
                if r.will_close or r.read(1):
                    c.close()
                    _line[0] = None
                if r.status >= 400:
                    raise urllib.error.HTTPError(url, r.status, r.reason, r.headers, io.BytesIO(b))
                return b
            except urllib.error.HTTPError:
                raise
            except TimeoutError:
                c.close()
                _line[0] = None
                raise
            except (OSError, http.client.HTTPException) as e:
                c.close()
                _line[0] = None
                if fresh:
                    raise e if isinstance(e, OSError) else OSError(type(e).__name__)
    finally:
        _line_lock.release()


def fetch(url, data=None, headers=None, timeout=12, limit=8_000_000):
    if data and url.startswith("https://" + GOOGLE):
        b = _kept(url, data, headers or UA, timeout, limit)
        if b is not None:
            return b.decode("utf-8", "replace")
    r = urllib.request.Request(url, data=data, headers=headers or UA)
    go = DIRECT.open if url.startswith("http://127.0.0.1") else urllib.request.urlopen
    with go(r, timeout=timeout) as x:
        return x.read(limit).decode("utf-8", "replace")


def cached_fetch(url):
    return fetch(url, timeout=8)


def josa(w, a, b):
    """받침에 맞는 조사: josa('노래','을','를') -> 노래를"""
    c = ord(w[-1]) if w else 0
    return w + (a if 0xAC00 <= c <= 0xD7A3 and (c - 0xAC00) % 28 else b)
