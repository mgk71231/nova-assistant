# -*- coding: utf-8 -*-
"""노트북 전체 조종: 어떤 앱이든 화면의 버튼을 읽어 번호를 붙이고, 누르고, 글을 넣는다.
윈도우의 화면 읽기 기능(UI Automation)을 쓴다. 결제·비밀번호·완전 삭제는 하지 않고, 보내기·지우기·끄기는 먼저 묻는다."""
import ctypes, queue, re, subprocess, threading, time
from ctypes import POINTER, byref, c_int, c_long, c_void_p, c_wchar_p
import body
from base import NOWIN, WIN, Ask, Oops, josa, note

PP = POINTER(c_void_p)
KIND = {50000: "버튼", 50002: "체크박스", 50003: "고르기", 50004: "입력칸", 50005: "링크", 50007: "항목", 50011: "메뉴", 50013: "선택", 50015: "조절 막대", 50019: "탭",
        50024: "항목", 50029: "항목", 50030: "본문", 50031: "버튼", 50035: "제목 칸"}
EDIT = ("입력칸", "본문", "고르기")
MAX = 90


class RECT(ctypes.Structure):
    _fields_ = [(k, c_long) for k in "ltrb"]


class POINT(ctypes.Structure):
    _fields_ = [("x", c_long), ("y", c_long)]


class GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


class VARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r", ctypes.c_ushort * 3), ("v", ctypes.c_longlong), ("p", c_void_p)]


if WIN:
    U, G = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32")
    H = c_void_p
    for n, r, a in (("GetWindowRect", c_int, [H, POINTER(RECT)]), ("WindowFromPoint", H, [POINT]), ("GetAncestor", H, [H, ctypes.c_uint]), ("SetCursorPos", c_int, [c_int, c_int]),
                    ("GetCursorPos", c_int, [POINTER(POINT)]), ("mouse_event", None, [ctypes.c_uint, c_int, c_int, c_int, ctypes.c_size_t]), ("GetClassNameW", c_int, [H, c_wchar_p, c_int]),
                    ("IsWindowVisible", c_int, [H]), ("IsIconic", c_int, [H]), ("GetWindowTextW", c_int, [H, c_wchar_p, c_int]), ("GetWindowThreadProcessId", ctypes.c_ulong, [H, POINTER(ctypes.c_ulong)]),
                    ("FindWindowW", H, [c_wchar_p, c_wchar_p]), ("GetForegroundWindow", H, []), ("GetSystemMetrics", c_int, [c_int]), ("IsWindowEnabled", c_int, [H]), ("GetWindowLongW", c_long, [H, c_int]),
                    ("EnumWindows", c_int, [c_void_p, H]), ("EnumChildWindows", c_int, [H, c_void_p, H]), ("ShowWindow", c_int, [H, c_int])):
        f = getattr(U, n)
        f.restype, f.argtypes = r, a
    ENUM = ctypes.WINFUNCTYPE(c_int, c_void_p, c_void_p)


# ---------- 윈도우에게 버튼 목록 물어보기 ----------
def com(p, i, types, *args):
    """COM 물건의 i번째 기능 부르기. 실패하면 OSError"""
    if not p:
        raise OSError("빈 물건")
    fn = ctypes.WINFUNCTYPE(c_long, c_void_p, *types)(ctypes.cast(p, POINTER(PP))[0][i])
    hr = fn(p, *args)
    if hr < 0:
        raise OSError(f"화면 읽기 {i}번 {hr & 0xffffffff:08x}")
    return hr


def drop(p):
    if p:
        ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(ctypes.cast(p, POINTER(PP))[0][2])(p)


def guid(s):
    g = GUID()
    ctypes.windll.ole32.CLSIDFromString(s, byref(g))
    return g


SECRET = re.compile(r"비밀 ?번호|암호|패스워드|password|passcode|\bPIN\b|카드 ?번호|주민|CVC|CVV", re.I)


class Reader:
    """버튼을 읽는 전용 일꾼에서만 쓴다"""

    def __init__(self):
        ole = ctypes.windll.ole32
        ole.CoInitializeEx(None, 0)
        self.a = c_void_p()
        hr = ole.CoCreateInstance(byref(guid("{ff48dba4-60ef-4201-aa87-54103eef594e}")), None, 1, byref(guid("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), byref(self.a))
        if hr < 0:
            raise OSError("화면 읽기를 못 켰어요")
        self.cond, self.cache = c_void_p(), c_void_p()
        try:
            for t in KIND:                             # 누르거나 쓸 수 있는 것만 달라고 한다
                c, o = c_void_p(), c_void_p()
                com(self.a, 23, (c_int, VARIANT, PP), 30003, VARIANT(vt=3, v=t), byref(c))
                if self.cond:
                    com(self.a, 28, (c_void_p, c_void_p, PP), self.cond, c, byref(o))
                    self.cond = o
                else:
                    self.cond = c
        except OSError as e:                           # 안 되면 전부 받아서 여기서 거른다
            note("cond", e)
            self.cond = c_void_p()
            com(self.a, 21, (PP,), byref(self.cond))
        com(self.a, 20, (PP,), byref(self.cache))
        for p in (30001, 30003, 30005, 30010, 30019, 30022):
            com(self.cache, 3, (c_int,), p)

    def read(self, h):
        e, arr, n, out = c_void_p(), c_void_p(), c_int(), []
        com(self.a, 6, (c_void_p, PP), h, byref(e))
        try:
            com(e, 8, (c_int, c_void_p, c_void_p, PP), 4, self.cond, self.cache, byref(arr))
            if not arr:
                return out
            com(arr, 3, (POINTER(c_int),), byref(n))
            for i in range(min(n.value, 3000)):
                x = c_void_p()
                com(arr, 4, (c_int, PP), i, byref(x))
                try:
                    out.append(self.one(x))
                except OSError:
                    pass
                finally:
                    drop(x)
        finally:
            drop(arr)
            drop(e)
        return [o for o in out if o]

    def one(self, x):
        off, on, pw, t, r, s = c_int(), c_int(1), c_int(), c_int(), RECT(), c_void_p()
        com(x, 53, (POINTER(c_int),), byref(t))
        com(x, 75, (POINTER(RECT),), byref(r))
        for i, v, prop in ((70, off, 30022), (60, on, 30010), (67, pw, 30019)):
            try:
                com(x, i, (POINTER(c_int),), byref(v))
            except OSError:                            # 못 물어보는 윈도우면 다른 길로 한 번 더
                try:
                    q = VARIANT()
                    com(x, 12, (c_int, POINTER(VARIANT)), prop, byref(q))
                    v.value = q.v & 0xFFFF
                except OSError:
                    pass
        com(x, 55, (PP,), byref(s))
        name = ctypes.wstring_at(s) if s else ""
        if s:
            ctypes.windll.oleaut32.SysFreeString(s)
        if off.value or not on.value or t.value not in KIND:
            return None
        return {"name": re.sub(r"\s+", " ", name).strip()[:240], "kind": KIND[t.value], "pw": bool(pw.value) or bool(t.value == 50004 and SECRET.search(name)), "l": r.l, "t": r.t, "r": r.r, "b": r.b}


CLASSIC = {"Button": "버튼", "Edit": "입력칸", "ComboBox": "고르기", "RichEdit20W": "입력칸", "RICHEDIT50W": "입력칸"}


def classic(h):
    """화면 읽기가 안 되는 옛날 앱: 창 안의 작은 창들을 직접 센다"""
    out = []

    def cb(c, _):
        k = cls(c)
        if k in CLASSIC and U.IsWindowVisible(c) and U.IsWindowEnabled(c):
            r, b = RECT(), ctypes.create_unicode_buffer(200)
            U.GetWindowRect(c, byref(r))
            if k == "Button":
                U.GetWindowTextW(c, b, 200)
            style = U.GetWindowLongW(c, -16)
            if not (k == "Button" and style & 15 == 7):            # 테두리 상자는 버튼이 아니다
                out.append({"name": re.sub(r"&(?=\S)|\s*\(&?\w\)$", "", b.value).strip(), "kind": "체크박스" if k == "Button" and style & 15 in (2, 3) else CLASSIC[k], "pw": bool(k == "Edit" and style & 0x20),
                            "l": r.l, "t": r.t, "r": r.r, "b": r.b})
        return 1
    U.EnumChildWindows(h, ENUM(cb), None)
    return out


JOBS, _reader = queue.Queue(), []


def _work():
    try:
        U.SetThreadDpiAwarenessContext.argtypes = [c_void_p]
        U.SetThreadDpiAwarenessContext(c_void_p(-4))   # 화면 배율이 달라도 자리를 정확히
    except (AttributeError, OSError):
        pass
    r = None
    while True:
        f, box = JOBS.get()
        try:
            if r is None:
                try:
                    r = Reader()
                except OSError as e:
                    note("reader", e)
                    r = False
            box.append((True, f(r)))
        except BaseException as e:
            box.append((False, e))
        box[0].set()


def on_screen(f, wait=9):
    """화면을 읽거나 누르는 일은 전용 일꾼 하나가 차례로 한다"""
    body.need_win()
    if not _reader:
        t = threading.Thread(target=_work, daemon=True)
        _reader.append(t)
        t.start()
    box = [threading.Event()]
    JOBS.put((f, box))
    if not box[0].wait(wait):
        _reader.clear()                                # 멈춘 앱에 붙잡힌 일꾼은 버리고 새로 뽑는다
        globals()["JOBS"] = queue.Queue()
        raise Oops("그 앱이 대답을 안 해요. 잠깐 뒤에 다시 말해 주세요")
    ok, v = box[1]
    if ok:
        return v
    if isinstance(v, Oops):
        raise v
    note("screen", type(v).__name__, v)
    raise Oops("화면을 읽지 못했어요")


def cls(h):
    b = ctypes.create_unicode_buffer(120)
    U.GetClassNameW(h, b, 120)
    return b.value


def pid(h):
    p = ctypes.c_ulong()
    U.GetWindowThreadProcessId(h, byref(p))
    return p.value


POPUP = re.compile(r"^#32768$|Popup|DropDown|ComboLBox|MenuWindow|^#32770$|Xaml_Windowed")


def popups(h):
    """그 앱이 띄운 메뉴나 작은 창 (제목이 없어서 창 목록에는 안 나온다)"""
    out, me = [], pid(h)

    def cb(w, _):
        if w != h and U.IsWindowVisible(w) and not U.IsIconic(w) and pid(w) == me and POPUP.search(cls(w)):
            r = RECT()
            U.GetWindowRect(w, byref(r))
            if r.r - r.l > 20 and r.b - r.t > 15:
                out.append(w)
        return 1
    U.EnumWindows(ENUM(cb), None)
    return out[:4]


def target(where=""):
    """지금 다룰 창 -> (창, 제목)"""
    body.need_win()
    if where == "작업 표시줄":
        return U.FindWindowW("Shell_TrayWnd", None), where
    fg = U.GetForegroundWindow()
    if fg and re.search(r"^(Windows\.UI\.Core\.CoreWindow|XamlExplorerHostIslandWindow|Shell_TrayWnd|TopLevelWindowForOverflowXamlIsland|ControlCenterWindow)$", cls(fg)):
        return fg, "윈도우 메뉴"                        # 시작 메뉴·검색창
    ws = [w for w in body.windows() if not U.IsIconic(w[0])]
    if not ws:
        raise Oops("열려 있는 창이 없어요. 먼저 앱을 열어 달라고 해 주세요")
    return ws[0]


def tidy(v, box):
    """겹치거나 안 보이는 것을 빼고, 위에서 아래로 번호를 매긴다"""
    out = []
    for k in v:
        l, t, r, b = max(k["l"], box[0]), max(k["t"], box[1]), min(k["r"], box[2]), min(k["b"], box[3])
        if r - l < 6 or b - t < 6 or (r - l) * (b - t) > .7 * (box[2] - box[0]) * (box[3] - box[1]) and k["kind"] not in EDIT:
            continue
        k = {**k, "l": l, "t": t, "r": r, "b": b, "x": (l + r) // 2, "y": (t + b) // 2}
        if k["kind"] in ("항목", "링크") and r - l > 500:              # 긴 줄은 가운데가 비어 있기도 해서 앞쪽을 누른다
            k["x"] = l + 120
        same = next((o for o in out if abs(o["x"] - k["x"]) < 9 and abs(o["y"] - k["y"]) < 9 and (o["name"] == k["name"] or not o["name"] or not k["name"])), None)
        if same:
            if k["name"] and not same["name"]:
                same["name"] = k["name"]
            same["pw"] = same["pw"] or k["pw"]
            continue
        out.append(k)
    out.sort(key=lambda k: k["t"])
    row, top = 0, None
    for k in out:
        if top is None or k["y"] - top > 14:
            row, top = row + 1, k["y"]
        k["row"] = row
    out.sort(key=lambda k: (k["row"], k["l"]))
    out = out[:MAX]
    for i, k in enumerate(out):
        k["n"] = i + 1
    return out


def screen_box():
    return tuple(U.GetSystemMetrics(i) for i in (76, 77)) + (U.GetSystemMetrics(76) + U.GetSystemMetrics(78), U.GetSystemMetrics(77) + U.GetSystemMetrics(79))


def rect(h):
    r = RECT()
    U.GetWindowRect(h, byref(r))
    return r.l, r.t, r.r, r.b


NOW = {"h": None, "box": None, "at": 0.0, "list": [], "title": "", "shown": False}


WARM = set()


def scan(where="", only=None):
    """맨 앞 창(또는 정해 준 창)의 누를 수 있는 것들을 읽는다 -> 목록"""
    h, title = where if isinstance(where, tuple) else target(where)
    if isinstance(where, tuple):
        where = ""
    if where == "" and title != "윈도우 메뉴":
        body.front(h)

    def job(r):
        S = screen_box()
        pops = popups(h) if not where else []
        out = []
        for w in pops + [h]:
            v = []
            if r:
                try:
                    v = r.read(w)
                    if "Chrome" in cls(w) and (w not in WARM or len(v) < 6):        # 크롬 계열은 처음 물어볼 때 목록을 만들기 시작한다. 더 안 늘 때까지 본다
                        same = 0
                        for _ in range(6):
                            time.sleep(.4)
                            v, n = r.read(w), len(v)
                            same = same + 1 if len(v) <= n else 0
                            if same == 2:
                                break
                        WARM.add(w)
                except OSError as e:
                    note("read", cls(w), e)
            if not v:
                v = classic(w)
            b = rect(w)
            v = [k for k in v if not only or only(k)]
            v = tidy(v, (max(b[0], S[0]), max(b[1], S[1]), min(b[2], S[2]), min(b[3], S[3])))
            for q in out:                                            # 메뉴에 가린 것은 뺀다
                pb = q[0]
                v = [k for k in v if not (pb[0] <= k["x"] <= pb[2] and pb[1] <= k["y"] <= pb[3])]
            out.append((b, v))
        v = [k for _, x in out for k in x][:MAX]
        for i, k in enumerate(v):
            k["n"] = i + 1
        return v, rect(h)
    v, b = on_screen(job)
    NOW.update(h=h, box=b, at=time.time(), list=v, title=title, shown=False)
    return v


LONG = re.compile(r"\d+ ?(시간|분|초)( \d+ ?(분|초))*( ?[-–] ?Shorts.*)?$|\d+ (hours?|minutes?|seconds?)(, \d+ (minutes?|seconds?))*$")
TUBE = re.compile(r"YouTube.*(Chrome|Edge|Whale|웨일)$")


def tube():
    """평소 쓰는 인터넷 창 가운데 유튜브가 떠 있는 것 -> (창, 제목) 또는 None. 맨 앞이거나 바로 뒤에 있을 때만"""
    if not WIN:
        return None
    return next((w for w in [w for w in body.windows() if not U.IsIconic(w[0])][:2] if TUBE.search(w[1])), None)


def videos():
    """그 창에 보이는 영상들. 영상 링크는 이름 끝에 길이가 붙어 있다. 위에서 아래로, 왼쪽에서 오른쪽으로 번호를 매긴다"""
    w = tube()
    if not w:
        return []
    for wait in (0, 1, 1.5):                           # 페이지가 막 열렸거나 크롬이 목록을 만드는 중이면 조금 기다린다
        time.sleep(wait)
        v = scan(w, lambda k: k["kind"] == "링크" and LONG.search(k["name"]))
        if v:
            break
    v.sort(key=lambda k: k["t"])
    row, top = 0, None
    for k in v:
        if top is None or k["t"] - top > 30:
            row, top = row + 1, k["t"]
        k["row"] = row
    v.sort(key=lambda k: (k["row"], k["l"]))
    for i, k in enumerate(v):
        k["n"] = i + 1
    NOW["list"] = v
    return v


def plain(s):
    return re.sub(r"[^0-9a-z가-힣]", "", s.lower())


def video(x):
    """'3', '2줄 1', '마지막', '제목 일부': 평소 쓰는 창의 유튜브에서 골라 바로 튼다"""
    v = videos()
    if not v:
        raise Oops("이 창에서는 영상을 못 알아봤어요. 번호 보여줘라고 하시거나, 유튜브 열어줘라고 하시면 제가 잘 아는 창으로 열게요")
    x = x.replace("쇼츠 ", "").strip()
    m = re.fullmatch(r"(\d+)줄 (\d+)", x)
    if m:
        k = next(iter([k for k in v if k["row"] == int(m[1])][int(m[2]) - 1:int(m[2])]), None) if int(m[2]) else None
    elif x == "마지막":
        k = v[-1]
    elif x.isdigit():
        k = next((k for k in v if k["n"] == int(x)), None)
    else:
        k = next((k for k in v if plain(x) and plain(x) in plain(k["name"])), None) or next((k for k in v if x.split() and all(plain(p) in plain(k["name"]) for p in x.split())), None)
    if not k:
        marks(v)
        raise Oops(f"그건 안 보여요. 영상 {len(v)}개에 번호를 붙였으니 번호로 말해 주세요")
    h, was = NOW["h"], NOW["title"]
    NOW["shown"] = False
    press_at(k)
    name = short(LONG.sub("", k["name"]).strip())
    for _ in range(15):                                # 창 제목이 바뀌면 진짜로 넘어간 것
        time.sleep(.2)
        t = next((t for w, t in body.windows() if w == h), was)
        if re.sub(r"^\(\d+\) ", "", t) != re.sub(r"^\(\d+\) ", "", was):
            return f"{name} 틀었어요"
    return f"{name} 눌렀는데 아직 안 넘어갔어요. 잠시 뒤에도 그대로면 다시 말해 주세요"


def fresh():
    """아까 읽은 번호를 그대로 믿어도 되나"""
    if not NOW["list"] or time.time() - NOW["at"] > 90:
        return False
    try:
        return on_screen(lambda r: rect(NOW["h"])) == NOW["box"] and not U.IsIconic(NOW["h"])
    except Oops:
        return False


def showing():
    return NOW["shown"] and time.time() - NOW["at"] < 90


# ---------- 번호표 ----------
class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", ctypes.c_uint), ("proc", c_void_p), ("a", c_int), ("b", c_int), ("inst", c_void_p), ("icon", c_void_p), ("cursor", c_void_p), ("brush", c_void_p), ("menu", c_wchar_p), ("name", c_wchar_p)]


class PAINT(ctypes.Structure):
    _fields_ = [("dc", c_void_p), ("erase", c_int), ("rc", RECT), ("x", c_int * 2), ("y", ctypes.c_ubyte * 32)]


MARKS, _over = {"list": [], "off": (0, 0)}, {}
KEY = 0x010203                                         # 이 색은 투명해진다


def _overlay():
    """클릭이 그대로 통과하는 투명한 창 위에 번호만 그린다"""
    try:
        U.SetThreadDpiAwarenessContext.argtypes = [c_void_p]
        U.SetThreadDpiAwarenessContext(c_void_p(-4))
    except (AttributeError, OSError):
        pass
    W = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
    U.DefWindowProcW.restype, U.DefWindowProcW.argtypes = ctypes.c_ssize_t, [c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    for f, r, a in ((G.CreateSolidBrush, c_void_p, [ctypes.c_uint]), (G.CreatePen, c_void_p, [c_int, c_int, ctypes.c_uint]), (G.SelectObject, c_void_p, [c_void_p, c_void_p]), (G.DeleteObject, c_int, [c_void_p]),
                    (G.RoundRect, c_int, [c_void_p] + [c_int] * 6), (G.SetBkMode, c_int, [c_void_p, c_int]), (G.SetTextColor, ctypes.c_uint, [c_void_p, ctypes.c_uint]), (G.CreateFontW, c_void_p, [c_int] * 5 + [ctypes.c_uint] * 8 + [c_wchar_p]),
                    (U.BeginPaint, c_void_p, [c_void_p, POINTER(PAINT)]), (U.EndPaint, c_int, [c_void_p, POINTER(PAINT)]), (U.FillRect, c_int, [c_void_p, POINTER(RECT), c_void_p]),
                    (U.DrawTextW, c_int, [c_void_p, c_wchar_p, c_int, POINTER(RECT), ctypes.c_uint]), (U.InvalidateRect, c_int, [c_void_p, c_void_p, c_int]), (U.GetMessageW, c_int, [c_void_p, c_void_p, ctypes.c_uint, ctypes.c_uint]),
                    (U.DispatchMessageW, ctypes.c_ssize_t, [c_void_p]), (U.CreateWindowExW, c_void_p, [ctypes.c_uint, c_wchar_p, c_wchar_p, ctypes.c_uint] + [c_int] * 4 + [c_void_p] * 4),
                    (U.SetLayeredWindowAttributes, c_int, [c_void_p, ctypes.c_uint, ctypes.c_ubyte, ctypes.c_uint]), (U.PostMessageW, c_int, [c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]),
                    (U.SetWindowPos, c_int, [c_void_p, c_void_p] + [c_int] * 4 + [ctypes.c_uint])):
        f.restype, f.argtypes = r, a
    font = G.CreateFontW(-17, 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 5, 0, "Malgun Gothic")
    clear, gold, pen = G.CreateSolidBrush(KEY), G.CreateSolidBrush(0x68C4FF), G.CreatePen(0, 2, 0x241507)

    def proc(h, m, w, l):
        if m == 0x0F:
            ps = PAINT()
            dc = U.BeginPaint(h, byref(ps))
            all_ = RECT(0, 0, 32000, 32000)
            U.FillRect(dc, byref(all_), clear)
            G.SelectObject(dc, font)
            G.SelectObject(dc, gold)
            G.SelectObject(dc, pen)
            G.SetBkMode(dc, 1)
            G.SetTextColor(dc, 0x241507)
            ox, oy = MARKS["off"]
            for n, x, y in MARKS["list"]:
                w_ = 14 + 10 * len(str(n))
                r = RECT(x - ox, y - oy, x - ox + w_, y - oy + 24)
                G.RoundRect(dc, r.l, r.t, r.r, r.b, 14, 14)
                U.DrawTextW(dc, str(n), -1, byref(r), 0x25)
            U.EndPaint(h, byref(ps))
            return 0
        if m == 0x400 + 7:                             # 새 번호표
            S = screen_box()
            MARKS["off"] = S[:2]
            if MARKS["list"]:
                U.SetWindowPos(h, c_void_p(-1), S[0], S[1], S[2] - S[0], S[3] - S[1], 0x50)
                U.InvalidateRect(h, None, 1)
            else:
                U.ShowWindow(h, 0)
            return 0
        return U.DefWindowProcW(h, m, w, l)
    keep = W(proc)
    wc = WNDCLASS(proc=ctypes.cast(keep, c_void_p), name="NovaMarks")
    U.RegisterClassW(byref(wc))
    h = U.CreateWindowExW(0x80000 | 0x20 | 8 | 0x80 | 0x08000000, "NovaMarks", "NOVA 번호", 0x80000000, 0, 0, 10, 10, None, None, None, None)
    U.SetLayeredWindowAttributes(h, KEY, 255, 1)
    _over["h"] = h
    _over["ok"].set()
    msg = ctypes.create_string_buffer(64)
    while U.GetMessageW(msg, None, 0, 0) > 0:
        U.DispatchMessageW(msg)


def marks(v):
    """번호표 붙이기. 빈 목록이면 치운다"""
    if not WIN or (not v and "h" not in _over):
        return
    if "ok" not in _over:
        _over["ok"] = threading.Event()
        threading.Thread(target=_overlay, daemon=True).start()
    if not _over["ok"].wait(3):
        return
    MARKS["list"] = [(k["n"], max(k["l"] - 6, screen_box()[0]), max(k["t"] - 8, screen_box()[1])) for k in v]
    U.PostMessageW(_over["h"], 0x400 + 7, 0, 0)
    NOW["shown"] = bool(v)
    if v:
        at = NOW["at"]

        def off():
            time.sleep(45)
            if NOW["at"] == at and NOW["shown"]:
                marks([])
        threading.Thread(target=off, daemon=True).start()


def numbers(x=""):
    if x == "off":
        marks([])
        NOW["shown"] = False
        return "번호를 치웠어요"
    v = scan("작업 표시줄" if re.search(r"작업 ?표시줄|아래 ?줄", x) else "")
    if not v:
        raise Oops("이 앱은 버튼 정보를 안 알려 줘요. 저장 버튼 눌러줘처럼 이름으로 말해 주시면 화면을 보고 찾아볼게요")
    marks(v)
    return f"{len(v)}개에 번호를 붙였어요. 몇 번 누를까요?"


# ---------- 누르기 ----------
# 돈이 나가거나 되돌릴 수 없는 것: 아예 안 한다
NEVER = re.compile(r"결제|구매|구입|주문하|바로 ?주문|송금|이체|후원|충전|결재|멤버십 ?가입|구독 ?(시작|신청)|영구 ?삭제|완전히? ?삭제|완전 ?삭제|휴지통 ?비우|포맷|초기화|공장 ?설정|"
                   r"\b(buy|pay|purchase|checkout|place order|subscribe|donate|format|factory reset|empty recycle bin|permanently)\b", re.I)
# 남에게 가거나 지워지거나 허락하는 것: 먼저 묻는다
CAREFUL = re.compile(r"보내기|전송|게시|올리기|업로드|발행|제출|댓글|답장|삭제|지우기|제거|탈퇴|로그아웃|초대|신고|허용|동의|수락|승인|설치|업데이트|구독|팔로우|좋아요|통화|전화|덮어쓰|바꾸기\(|저장 ?안|"
                     r"\b(send|post|publish|submit|upload|delete|remove|sign ?out|log ?out|invite|report|allow|agree|accept|approve|install|uninstall|subscribe|follow|like|call|reply|replace|overwrite|don.?t save)\b", re.I)
SAME = {"저장": "save", "열기": "open", "취소": "cancel", "확인": "ok", "닫기": "close", "보내기": "send", "검색": "search", "파일": "file", "편집": "edit", "보기": "view", "다음": "next", "이전": "back",
        "설정": "settings", "새로만들기": "new", "내보내기": "export", "가져오기": "import", "재생": "play", "삭제": "delete", "도움말": "help", "뒤로": "back", "홈": "home", "공유": "share", "다운로드": "download",
        "예": "yes", "아니요": "no", "로그인": "sign in", "추가": "add", "최소화": "minimize", "최대화": "maximize", "삽입": "insert", "인쇄": "print"}
WORD = r" ?(버튼|단추|메뉴|탭|칸|창|링크|아이콘|체크 ?박스|항목|글자|그림)$"


def key(s):
    return re.sub(r"[^\w가-힣]", "", s).lower()


def match(v, name):
    """이름으로 찾기 -> 가장 잘 맞는 것들"""
    want = key(re.sub(WORD, "", name.strip())) or key(name)
    alt = key(SAME.get(want, "")) or None
    kind = re.search(WORD, name.strip())
    best, out = 0, []
    for k in v:
        n = key(k["name"])
        if not n:
            continue
        s = 0
        for w in (want, alt):
            if w:
                s = max(s, 5 if n == w else 4 if re.match(re.escape(w) + r"(ctrl|alt|[a-z]$|f\d)", n) or n.startswith(w) and len(n) <= len(w) + 4 else 3 if n.startswith(w) else 2 if len(w) > 1 and w in n else 0)
        if s and kind and k["kind"].startswith(kind[1][:2]):
            s += .5
        if s > best:
            best, out = s, [k]
        elif s and s == best:
            out.append(k)
    return out


def choose(name, kinds=None):
    v = scan()
    if kinds:
        v = [k for k in v if k["kind"] in kinds]
    hit = match(v, name)
    if len(hit) > 1:
        names = {k["name"] for k in hit}
        if len(names) > 1 or len(hit) > 1 and max(abs(a["x"] - b["x"]) + abs(a["y"] - b["y"]) for a in hit for b in hit) > 12:
            for i, k in enumerate(hit[:20]):
                k["n"] = i + 1
            NOW["list"] = hit[:20]
            marks(hit[:20])
            raise Oops(f"{josa(name, '이', '가')} {len(hit[:20])}개 있어요. 번호를 붙였으니 몇 번인지 말해 주세요")
    return hit[0] if hit else None


def by_number(n):
    if not fresh():
        shown = NOW["shown"]
        old = next((k for k in NOW["list"] if k["n"] == n), None)
        v = scan()
        if shown and old:                              # 창이 움직였으면 같은 것을 다시 찾는다
            k = next((k for k in v if k["name"] == old["name"] and k["kind"] == old["kind"] and k["name"]), None)
            if k:
                return k
            marks(v)
            raise Oops("화면이 바뀌어서 번호를 새로 붙였어요. 다시 말해 주세요")
    k = next((k for k in NOW["list"] if k["n"] == n), None)
    if not k:
        raise Oops(f"번호는 {len(NOW['list'])}번까지 있어요" if NOW["list"] else "먼저 번호 보여줘라고 해 주세요")
    return k


LASTPOS = [None]
CHAT = re.compile(r"카카오톡|KakaoTalk|디스코드|Discord|슬랙|Slack|텔레그램|Telegram|라인|LINE|Messenger|메신저|WhatsApp|Teams|메일|Mail|Outlook|Instagram|인스타그램|채팅|Threads|DM", re.I)


def moved():
    """우리가 놓은 자리에서 마우스가 움직였나 = 사용자가 직접 만지는 중"""
    if not WIN or not LASTPOS[0]:
        return False
    x, y = on_screen(lambda r: spot())
    return abs(x - LASTPOS[0][0]) + abs(y - LASTPOS[0][1]) > 40


def spot():
    p = POINT()
    U.GetCursorPos(byref(p))
    return p.x, p.y


def hit(x, y, how="", h=None):
    def job(r):
        if h:
            w = U.WindowFromPoint(POINT(x, y))
            root = U.GetAncestor(w, 2) if w else None
            if root and root != h and pid(root) != pid(h):
                return False
        U.SetCursorPos(x, y)
        time.sleep(.05)
        d, u = (8, 16) if how == "우클릭" else (2, 4)
        for _ in range(2 if how == "더블" else 1):
            U.mouse_event(d, 0, 0, 0, 0)
            time.sleep(.03)
            U.mouse_event(u, 0, 0, 0, 0)
            time.sleep(.06)
        LASTPOS[0] = spot()
        return True
    if not on_screen(job):
        raise Oops("다른 창에 가려져 있어서 못 눌렀어요. 그 창을 앞으로 가져와 달라고 해 주세요")


def press_at(k, how=""):
    h = NOW["h"]
    keep = NOW["shown"]
    marks([])
    if NOW["title"] not in ("윈도우 메뉴", "작업 표시줄") and U.GetForegroundWindow() != h and pid(U.GetForegroundWindow() or 0) != pid(h):
        body.front(h)
    hit(k["x"], k["y"], how, h if NOW["title"] not in ("윈도우 메뉴", "작업 표시줄") else None)
    NOW["at"] = 0
    if keep and how != "더블":                         # 번호로 누르는 중이면 바뀐 화면에 다시 붙여 준다
        def again():
            time.sleep(.9)
            try:
                marks(scan())
            except Oops:
                pass
        threading.Thread(target=again, daemon=True).start()
    return f"{short(k['name'])} 눌렀어요" if k["name"] else "눌렀어요"


def short(s):
    s = re.sub(r"\s*(Ctrl|Alt|Shift)\+\S+|\([A-Z]\)", "", s).strip()
    return s if len(s) < 22 else s[:20].rsplit(" ", 1)[0]


def guard(label, go, kind=""):
    """위험한 단추를 거르고, 조심할 것은 되묻는다"""
    if len(label) > 26 and kind in ("항목", "링크", "탭"):      # 긴 글 제목은 단추가 아니라 내용이다
        return go()
    if NEVER.search(label):
        raise Oops("결제나 완전히 지우는 단추는 제가 누르지 않아요. 직접 눌러 주세요")
    if CAREFUL.search(label):
        raise Ask(f"{josa(short(label), '을', '를')} 진짜 누를까요?", go)
    return go()


LOOK = [None]                                          # 버튼 정보가 없을 때 화면 사진으로 찾는 함수 (mind가 넣어 준다)


def click(x):
    """'5', '5 더블', '저장 버튼', '저장 우클릭'"""
    x = x.strip()
    how = "더블" if re.search(r" ?(더블|두 ?번)( ?클릭)?$", x) else "우클릭" if re.search(r" ?(오른쪽 ?클릭|우클릭)$", x) else ""
    x = re.sub(r" ?(더블( ?클릭)?|두 ?번( ?클릭)?|오른쪽 ?클릭|우클릭)$", "", x).strip()
    if not x:
        raise Oops("무엇을 누를지 못 들었어요")
    m = re.fullmatch(r"(\d+) ?번?", x)
    if m:
        k = by_number(int(m[1]))
        return guard(k["name"], lambda: press_at(k, how), k["kind"])
    if NEVER.search(x):
        raise Oops("결제나 완전히 지우는 단추는 제가 누르지 않아요. 직접 눌러 주세요")
    k = choose(x)
    if k:
        return guard(k["name"], lambda: press_at(k, how), k["kind"])
    if not LOOK[0]:
        raise Oops(f"지금 화면에서 {josa(x, '을', '를')} 못 찾았어요")
    p = LOOK[0](x)                                     # (x, y, 보이는 글자)
    return guard(x + " " + p[2], lambda: (hit(p[0], p[1], how), f"화면을 보고 {josa(short(x), '을', '를')} 눌렀어요")[1])


def write(x):
    """'검색|캐럴' 또는 '3|캐럴': 그 칸에 글 넣기. 엔터는 누르지 않는다"""
    where, bar, text = x.partition("|")
    where, text = (where.strip(), text.strip()) if bar else ("", x.strip())
    if not text:
        raise Oops("무엇을 쓸지 못 들었어요")
    if SECRET.search(where):
        raise Oops("비밀번호나 카드 번호는 제가 쓰지 않아요. 직접 써 주세요")
    if where.isdigit():
        k = by_number(int(where))
    elif where:
        k = choose(where, EDIT)
        if not k:
            v = [e for e in NOW["list"] if e["kind"] in EDIT]
            box = [e for e in v if e["kind"] == "입력칸"] or v
            if len(box) == 1:                          # 칸이 하나뿐이면 그 칸
                k = box[0]
            elif box:
                for i, e in enumerate(box):
                    e["n"] = i + 1
                NOW["list"] = box
                marks(box)
                raise Oops("어느 칸인지 헷갈려요. 번호를 붙였으니 2번에 뭐라고 써줘처럼 말해 주세요")
            elif LOOK[0]:
                p = LOOK[0](where + " 입력칸")
                hit(p[0], p[1])
                time.sleep(.2)
                body.type_text(text)
                return "써 넣었어요"
            else:
                raise Oops("글을 쓸 칸을 못 찾았어요")
    else:
        return body.type_text(text)
    if k["pw"]:
        raise Oops("비밀번호는 제가 쓰지 않아요. 직접 써 주세요")
    marks([])
    if U.GetForegroundWindow() != NOW["h"]:
        body.front(NOW["h"])
    hit(k["x"], k["y"], "", NOW["h"])
    time.sleep(.2)
    if k["kind"] != "본문" and k["b"] - k["t"] < 90:    # 한 줄짜리 칸은 있던 글을 바꾸고, 큰 글판에는 이어서 쓴다
        body.tap(0x11, 0x41)
        time.sleep(.05)
    body.type_text(text)
    NOW["at"] = 0
    return "써 넣었어요"


def see():
    """AI가 다음에 할 일을 정하도록 지금 화면의 목록을 글로"""
    v = scan()
    if not v:
        return f"창 '{NOW['title'][:60]}': 버튼 정보를 안 알려 주는 앱. 이름으로 screen_click을 쓰면 화면 사진에서 찾는다"
    return f"창 '{NOW['title'][:60]}'. 번호와 이름:\n" + "\n".join(f"{k['n']}. [{k['kind']}] {'(비밀번호 칸)' if k['pw'] else k['name'][:50] or '(이름 없음)'}" for k in v[:70])


def enter():
    """엔터. 메신저나 메일 창에서는 보내기가 되므로 먼저 묻는다"""
    h, title = target()

    def go():
        if title != "윈도우 메뉴":
            body.front(h)
            time.sleep(.1)
        body.tap(0x0D)
        return "엔터 눌렀어요"
    if CHAT.search(title) or CHAT.search(" ".join(body.open_apps()[:1])):
        raise Ask("엔터를 누르면 메시지가 보내질 수 있어요. 진짜 누를까요?", go)
    return go()


# ---------- 손으로 조작 ----------
HAND = {"down": False, "at": 0.0, "pos": None, "wait": 0.0}


def hand(events):
    """카메라가 읽은 손 움직임을 마우스로. 자리는 화면을 0~1로 잰 값"""
    body.need_win()
    try:
        U.SetThreadDpiAwarenessContext.argtypes = [c_void_p]
        U.SetThreadDpiAwarenessContext(c_void_p(-4))
    except (AttributeError, OSError):
        pass
    w, h = U.GetSystemMetrics(0), U.GetSystemMetrics(1)
    if time.time() - HAND["at"] > 1:                   # 한참 만이면 그동안 마우스가 움직인 건 당연하다
        HAND["pos"] = None
    HAND["at"] = time.time()
    p = spot()
    if HAND["pos"] and not HAND["down"] and abs(p[0] - HAND["pos"][0]) + abs(p[1] - HAND["pos"][1]) > 14:
        HAND["wait"] = time.time() + 1.5               # 진짜 마우스를 만지고 있으면 손은 비켜 준다
    HAND["pos"] = p
    if time.time() < HAND["wait"]:
        return
    for e in events[:12]:
        k = e.get("ev") if isinstance(e, dict) else None
        x, y = e.get("x") if k else None, e.get("y") if k else None
        if all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in (x, y)):
            U.SetCursorPos(int(x * (w - 1)), int(y * (h - 1)))
        if k == "down" and not HAND["down"]:
            HAND["down"] = True
            U.mouse_event(2, 0, 0, 0, 0)
            threading.Thread(target=_letgo, daemon=True).start()
        elif k == "up" and HAND["down"]:
            HAND["down"] = False
            U.mouse_event(4, 0, 0, 0, 0)
        elif k == "right" and not HAND["down"]:
            U.mouse_event(8, 0, 0, 0, 0)
            U.mouse_event(16, 0, 0, 0, 0)
        elif k == "wheel" and isinstance(e.get("n"), int):
            U.mouse_event(0x800, 0, 0, max(-5, min(5, e["n"])) * -120, 0)
    HAND["pos"] = spot()


def _letgo():
    """손이 사라지거나 화면이 꺼지면 누르고 있던 것을 꼭 놓는다"""
    t0 = time.time()
    while HAND["down"]:
        time.sleep(.1)
        if time.time() - max(HAND["at"], t0) > 3:
            HAND["down"] = False
            U.mouse_event(4, 0, 0, 0, 0)


# ---------- 전원 ----------
OFF = {"timer": None, "what": ""}
POWER = {"off": ("컴퓨터를 끌", "꺼요", ["/s", "/t", "0"]), "restart": ("컴퓨터를 다시 시작할", "다시 시작해요", ["/r", "/t", "0"])}


def power(x, sure=False):
    x = {"끄기": "off", "종료": "off", "재시작": "restart", "재부팅": "restart", "절전": "sleep", "취소": "cancel"}.get(x, x)
    if x == "cancel":
        t, OFF["timer"] = OFF["timer"], None
        if not t:
            raise Oops("끄려고 기다리는 중이 아니에요")
        t.cancel()
        return "컴퓨터 끄기를 취소했어요"
    body.need_win()
    if x == "sleep":
        def nap():
            threading.Timer(3, lambda: ctypes.windll.powrprof.SetSuspendState(0, 0, 0)).start()
            return "절전 모드로 들어갈게요"
        if sure:
            return nap()
        raise Ask("절전 모드로 들어갈까요?", nap)
    if x not in POWER:
        raise Oops("끄기, 다시 시작, 절전 중에 말해 주세요")
    ask, will, arg = POWER[x]
    sec = 60 if sure else 10

    def go():
        if OFF["timer"]:
            OFF["timer"].cancel()

        def run():
            OFF["timer"] = None
            subprocess.Popen(["shutdown", *arg], creationflags=NOWIN)          # 강제로 끄지 않으므로 저장 안 한 앱이 있으면 윈도우가 멈춰 준다
        OFF["timer"] = threading.Timer(sec, run)
        OFF["timer"].daemon = True
        OFF["timer"].start()
        return f"{sec}초 뒤에 {will}. 그만두려면 취소라고 해 주세요"
    if sure:
        return go()
    raise Ask(f"{ask}까요? 저장 안 한 게 있으면 먼저 저장해 주세요", go)
