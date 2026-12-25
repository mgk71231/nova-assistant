# -*- coding: utf-8 -*-
"""선택 설치: 사람 목소리(Supertonic)와 노트북 AI(Ollama). 버튼을 눌렀을 때만 내려받는다."""
import atexit, base64, json, os, queue, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, webbrowser
from collections import OrderedDict
from pathlib import Path
from base import DIRECT, HERE, NOWIN, WIN, Oops, fetch, note

HOME = Path.home() / ".nova"
VENV = HOME / "voice"
PY = VENV / ("Scripts/python.exe" if WIN else "bin/python")
MARK = HOME / "voice-ready.txt"
VOICES = ["X1", "X2", "X3"] + [f"{s}{i}" for s in "MF" for i in range(1, 6)]
voice = {"state": "none", "msg": ""}                   # none, busy, ready, error
ai = {"state": "none", "msg": ""}                      # none, busy, ready, error, missing
_p, _q, _lock, _cache = None, None, threading.Lock(), OrderedDict()


def _env():
    e = {**os.environ, "SUPERTONIC_CACHE_DIR": str(HOME / "voice-model"), "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
         "HF_HUB_DISABLE_PROGRESS_BARS": "1", "PYTHONUTF8": "1", "SUPERTONIC_INTRA_OP_THREADS": str(max(2, min(4, (os.cpu_count() or 4) // 4)))}
    e.pop("PYTHONHOME", None)
    return e


def _stop():
    global _p
    p, _p = _p, None
    if p and p.poll() is None:
        p.kill()


atexit.register(_stop)


def _start(wait):
    """음성 프로그램 켜기. 처음에는 목소리 파일을 받느라 오래 걸린다."""
    global _p, _q
    _stop()
    p = subprocess.Popen([str(PY), "-u", str(HERE / "voice_worker.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         env=_env(), creationflags=NOWIN)
    q = queue.Queue()

    def read():
        for line in p.stdout:
            try:
                q.put(json.loads(line))
            except ValueError:
                pass
        q.put({"error": "꺼짐"})
    threading.Thread(target=read, daemon=True).start()
    _p, _q = p, q
    try:
        r = q.get(timeout=wait)
    except queue.Empty:
        r = {"error": "시간 초과"}
    if not r.get("ready"):
        _stop()
        raise RuntimeError(r.get("error") or "켜지지 않음")


def _percent():
    """목소리 파일을 얼마나 받았는지 화면에 보여 준다"""
    while voice["state"] == "busy" and voice["msg"].startswith("3단계"):
        n = 0
        for d in (HOME / ".voice-model.tmp", HOME / "voice-model"):
            for r, _, fs in os.walk(d):
                for f in fs:
                    try:
                        n += os.path.getsize(os.path.join(r, f))
                    except OSError:
                        pass
        voice["msg"] = f"3단계: 목소리 파일을 받는 중이에요. {min(99, n * 100 // 404_000_000)}퍼센트"
        threading.Event().wait(1.5)


def _voice_job():
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        if not (MARK.is_file() and PY.is_file()):
            voice.update(state="busy", msg="1단계: 준비하는 중이에요")
            for args, m in (([sys.executable, "-m", "venv", "--clear", str(VENV)], "1단계: 준비하는 중이에요"),
                            ([str(PY), "-m", "pip", "install", "--disable-pip-version-check", "--only-binary=:all:", "supertonic==1.3.1"], "2단계: 음성 엔진을 받는 중이에요")):
                voice["msg"] = m
                r = subprocess.run(args, capture_output=True, timeout=1800, creationflags=NOWIN)
                if r.returncode:
                    note("voice install", m, (r.stderr or r.stdout).decode("utf-8", "replace")[-280:])
                    raise RuntimeError("이 파이썬 버전에는 음성 엔진이 아직 안 맞아요. 파이썬 3.13으로 하면 돼요" if sys.version_info[:2] > (3, 14) else "음성 엔진을 받지 못했어요. 인터넷을 확인해 주세요")
            voice["msg"] = "3단계: 목소리 파일을 받는 중이에요. 약 400MB라 몇 분 걸려요"
            threading.Thread(target=_percent, daemon=True).start()
        else:
            voice.update(state="busy", msg="목소리를 켜는 중이에요")
        with _lock:
            _start(2400)
        MARK.write_text("ok", "utf-8")
        voice.update(state="ready", msg="사람 목소리를 쓰고 있어요")
    except Exception as e:
        note("voice", type(e).__name__, e)
        t = str(e)
        voice.update(state="error", msg=t if t.startswith(("이 파이썬", "음성 엔진을")) else "목소리 파일을 받지 못했어요. 인터넷을 확인하고 다시 눌러 주세요")


def install_voice():
    if voice["state"] in ("busy", "ready"):
        return
    voice.update(state="busy", msg="시작하는 중이에요")
    threading.Thread(target=_voice_job, daemon=True).start()


def speak(text, name, speed):
    """-> wav 바이트"""
    text = " ".join(text.split())[:300]
    if voice["state"] != "ready" or not text:
        raise Oops("사람 목소리가 아직 없어요")
    k = (text, name if name in VOICES else "X1", round(max(.7, min(1.6, speed)), 2))
    if not _lock.acquire(timeout=3):                   # 앞의 소리가 밀려 있으면 기다리게 하지 않는다
        raise Oops("목소리가 밀려 있어요")
    try:
        if k in _cache:
            _cache.move_to_end(k)
            return _cache[k]
        for again in (False, True):
            try:
                if _p is None or _p.poll() is not None:
                    _start(120)
                _p.stdin.write(json.dumps({"text": k[0], "voice": k[1], "speed": k[2]}).encode() + b"\n")
                _p.stdin.flush()
                r = _q.get(timeout=15)
                if "wav" not in r:
                    raise RuntimeError(r.get("error"))
                b = base64.b64decode(r["wav"])
                _cache[k] = b
                while len(_cache) > 60:
                    _cache.popitem(last=False)
                return b
            except (OSError, RuntimeError, queue.Empty) as e:
                note("voice speak", type(e).__name__, e)
                _stop()
                if again or isinstance(e, queue.Empty):
                    threading.Thread(target=_voice_job, daemon=True).start()       # 뒤에서 다시 켜 둔다
                    raise Oops("목소리를 만들지 못했어요")
    finally:
        _lock.release()


def probe():
    """목소리 하나 만드는 데 걸리는 시간"""
    if voice["state"] != "ready":
        return "크롬 기본 음성"
    t = time.time()
    try:
        speak(f"네, 지금 {int(t) % 97}번째로 속도를 재고 있어요.", "X1", 1.0)
        return f"{time.time() - t:.1f}초"
    except Oops as e:
        return str(e)


# ---------- 노트북 AI (Ollama) ----------
API, MODEL = "http://127.0.0.1:11434", "qwen3.5:4b"
_srv = None


def models():
    """이 노트북에서 돌릴 만한 대화 모델, 좋은 순서"""
    try:
        ms = json.loads(fetch(API + "/api/tags", timeout=1.5))["models"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    ok = [m for m in ms if not any(x in m["name"] for x in ("embed", "cloud", "coder", "bge", "ocr")) and 3e8 < m.get("size", 0) < 8e9]
    return [m["name"] for m in sorted(ok, key=lambda m: (not m["name"].startswith(MODEL), abs(m["size"] - 3.4e9)))]


def ollama_exe():
    p = Path(os.environ.get("LOCALAPPDATA", "?")) / "Programs/Ollama/ollama.exe"
    return str(p) if p.is_file() else shutil.which("ollama")


def wake_ai():
    """깔려 있으면 조용히 켜 둔다"""
    global _srv
    m = models()
    if m is None and ollama_exe():
        try:
            _srv = subprocess.Popen([ollama_exe(), "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN)
            atexit.register(lambda: _srv.poll() is None and _srv.terminate())
        except OSError as e:
            note("ollama", e)
        for _ in range(12):
            m = models()
            if m is not None:
                break
            threading.Event().wait(1)
    if ai["state"] != "busy":
        ai.update(state="ready", msg=f"노트북 AI를 쓸 수 있어요 ({m[0]})") if m else ai.update(state="none" if m is not None or ollama_exe() else "missing", msg="")
    return m


def _ai_job():
    try:
        if wake_ai() is None:
            webbrowser.open("https://ollama.com/download/windows")
            ai.update(state="missing", msg="열린 페이지에서 Ollama를 설치한 다음 다시 눌러 주세요")
            return
        r = urllib.request.Request(API + "/api/pull", json.dumps({"model": MODEL}).encode(), {"Content-Type": "application/json"})
        done = False
        with DIRECT.open(r, timeout=600) as x:
            for line in x:
                d = json.loads(line)
                if d.get("error"):
                    raise RuntimeError(d["error"])
                if d.get("total"):
                    ai["msg"] = f"노트북 AI를 받는 중이에요. {d.get('completed', 0) / d['total'] * 100:.0f}퍼센트"
                done = done or d.get("status") == "success"
        if not done:
            raise RuntimeError("끝까지 못 받음")
        ai.update(state="ready", msg=f"노트북 AI를 쓸 수 있어요 ({MODEL})")
    except Exception as e:
        note("ai install", type(e).__name__, e)
        ai.update(state="error", msg="노트북 AI를 받지 못했어요. 다시 누르면 이어서 받아요")


def install_ai():
    if ai["state"] in ("busy", "ready"):
        return
    ai.update(state="busy", msg="확인하는 중이에요")
    threading.Thread(target=_ai_job, daemon=True).start()


def boot():
    if MARK.is_file() and PY.is_file():
        install_voice()
    threading.Thread(target=wake_ai, daemon=True).start()


def ask(system, msgs, model):
    def go(extra):
        d = {"model": model, "stream": False, "keep_alive": "5m", "options": {"num_predict": 220, "num_ctx": 4096}, **extra,
             "messages": [{"role": "system", "content": system}] + [{"role": r, "content": t} for r, t in msgs]}
        return json.loads(fetch(API + "/api/chat", json.dumps(d).encode(), {"Content-Type": "application/json"}, 150))["message"]["content"]
    try:
        try:
            t = go({"think": False})
        except urllib.error.HTTPError:
            t = go({})
    except (OSError, ValueError, KeyError, TypeError) as e:
        note("ollama", type(e).__name__, e)
        raise Oops("노트북 AI가 답을 못 했어요")
    t = t.split("</think>")[-1].strip()
    if not t:
        raise Oops("노트북 AI가 답을 못 했어요")
    return t
