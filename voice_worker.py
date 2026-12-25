# -*- coding: utf-8 -*-
"""사람 같은 목소리를 만드는 별도 프로그램 (Supertonic 3, 이 컴퓨터 안에서만 돈다)"""
import base64, io, json, os, sys, time, wave
pipe = os.fdopen(os.dup(1), "w", encoding="ascii")     # 라이브러리가 찍는 글이 답과 섞이지 않게
os.dup2(2, 1)


def tell(d):
    pipe.write(json.dumps(d) + "\n")
    pipe.flush()


def full_speed():
    """창이 없는 프로그램을 윈도우가 절전용 느린 코어로 보내지 않게 한다"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        class Power(ctypes.Structure):
            _fields_ = [("version", ctypes.c_ulong), ("control", ctypes.c_ulong), ("state", ctypes.c_ulong)]
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        me, p = ctypes.c_void_p(k.GetCurrentProcess()), Power(1, 1, 0)
        k.SetPriorityClass(me, 0x8000)
        k.SetProcessInformation(me, 4, ctypes.byref(p), ctypes.sizeof(p))
    except (OSError, AttributeError):
        pass


def no_spin():
    """일꾼끼리 서로 기다리며 CPU를 태우지 않게 (섞인 코어 노트북에서 몇 배 빨라진다)"""
    try:
        import onnxruntime as ort
        base = ort.SessionOptions

        class Calm(base):
            def __init__(self):
                super().__init__()
                self.add_session_config_entry("session.intra_op.allow_spinning", "0")
        ort.SessionOptions = Calm
    except (ImportError, AttributeError, TypeError):
        pass


full_speed()
steps = 5
try:
    import numpy as np
    import tone
    no_spin()
    from supertonic import TTS
    tts = TTS(model="supertonic-3", auto_download=True)
    rate, styles = int(getattr(tts, "sample_rate", 44100)), {}
    styles["X1"] = tts.get_voice_style(voice_name="M4")
    tts.synthesize("네.", voice_style=styles["X1"], total_steps=steps, speed=1.0, lang="ko")    # 첫마디가 느리지 않게 미리 한 번
    tell({"ready": True})
except Exception as e:
    tell({"ready": False, "error": f"{type(e).__name__}: {e}"[:300]})
    sys.exit(1)
for line in sys.stdin.buffer:
    try:
        d = json.loads(line)
        v = d["voice"]
        if v not in styles:
            mine = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voices", v + ".json")   # 직접 섞어 만든 목소리
            styles[v] = tts.get_voice_style_from_path(mine) if os.path.isfile(mine) else tts.get_voice_style(voice_name="M4" if v[0] == "X" else v)
        t = time.time()
        wav, _ = tts.synthesize(d["text"], voice_style=styles[v], total_steps=steps, speed=float(d["speed"]), lang="ko")
        a = np.asarray(wav, dtype=np.float64).reshape(-1)
        cost = (time.time() - t) / max(.3, a.size / rate)      # 1보다 크면 말하는 것보다 만드는 게 느리다
        steps = 3 if cost > .7 else 5 if cost < .25 else steps
        try:
            a = tone.even(a, rate, v)
        except Exception as e:                         # 보정이 안 되면 원래 소리 그대로
            print("tone", type(e).__name__, e, file=sys.stderr)
        pcm = (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()
        b = io.BytesIO()
        with wave.open(b, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm)
        tell({"wav": base64.b64encode(b.getvalue()).decode(), "took": round(time.time() - t, 2)})
    except Exception as e:
        tell({"error": f"{type(e).__name__}: {e}"[:300]})
