# -*- coding: utf-8 -*-
"""몸: 윈도우 컴퓨터 조종. 여기 적힌 일만 할 수 있다 (파일 삭제·전송·결제 없음)"""
import base64, ctypes, json, os, re, shutil, subprocess, threading, time, urllib.parse, webbrowser
from pathlib import Path
from base import DATA, NOWIN, WIN, Oops, note

V, I, B = ctypes.c_void_p, ctypes.c_int, ctypes.c_bool
if WIN:
    U, K = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    try:
        DWM = ctypes.WinDLL("dwmapi")
    except OSError:
        DWM = None
    ENUM = ctypes.WINFUNCTYPE(B, V, V)
    for f, r, a in (("EnumWindows", B, [ENUM, V]), ("GetWindowTextLengthW", I, [V]), ("GetWindowTextW", I, [V, ctypes.c_wchar_p, I]),
                    ("IsWindowVisible", B, [V]), ("IsIconic", B, [V]), ("ShowWindow", B, [V, I]), ("SetForegroundWindow", B, [V]),
                    ("GetForegroundWindow", V, []), ("PostMessageW", B, [V, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]),
                    ("GetWindowLongW", ctypes.c_long, [V, I]), ("OpenClipboard", B, [V]), ("CloseClipboard", B, []), ("EmptyClipboard", B, []),
                    ("GetClipboardData", V, [ctypes.c_uint]), ("SetClipboardData", V, [ctypes.c_uint, V]),
                    ("keybd_event", None, [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_uint, ctypes.c_size_t]),
                    ("RegisterHotKey", B, [V, I, ctypes.c_uint, ctypes.c_uint]), ("MoveWindow", B, [V, I, I, I, I, B]),
                    ("SystemParametersInfoW", B, [ctypes.c_uint, ctypes.c_uint, V, ctypes.c_uint]), ("GetWindowThreadProcessId", ctypes.c_ulong, [V, ctypes.POINTER(ctypes.c_ulong)])):
        getattr(U, f).restype, getattr(U, f).argtypes = r, a
    for f, r, a in (("GlobalAlloc", V, [ctypes.c_uint, ctypes.c_size_t]), ("GlobalLock", V, [V]), ("GlobalUnlock", B, [V]), ("GetLogicalDrives", ctypes.c_ulong, []), ("GetDriveTypeW", ctypes.c_uint, [ctypes.c_wchar_p]),
                    ("OpenProcess", V, [ctypes.c_ulong, B, ctypes.c_ulong]), ("CloseHandle", B, [V]), ("QueryFullProcessImageNameW", B, [V, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)])):
        getattr(K, f).restype, getattr(K, f).argtypes = r, a


def need_win():
    if not WIN:
        raise Oops("이 기능은 윈도우에서만 돼요")


def tap(*keys):
    need_win()
    ext = lambda k: 1 if k == 0x5B or 0x21 <= k <= 0x28 or 0xAD <= k <= 0xB3 else 0
    for k in keys:
        U.keybd_event(k, 0, ext(k), 0)
    for k in reversed(keys):
        U.keybd_event(k, 0, 2 | ext(k), 0)


def powershell(script, timeout=25):
    need_win()
    code = "$ProgressPreference='SilentlyContinue';$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + script
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand",
                            base64.b64encode(code.encode("utf-16-le")).decode()], capture_output=True, timeout=timeout, creationflags=NOWIN)
    except (OSError, subprocess.TimeoutExpired) as e:
        note("powershell", type(e).__name__)
        raise Oops("윈도우가 응답하지 않아요")
    if r.returncode:
        note("powershell", r.returncode, r.stderr.decode("utf-8", "replace")[-200:])
        raise Oops("윈도우가 그 작업을 거절했어요")
    return r.stdout.decode("utf-8", "replace").lstrip("\ufeff")


# ---------- 크롬 ----------
def find_chrome():
    c = [Path(os.environ[v]) / "Google/Chrome/Application/chrome.exe" for v in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "LOCALAPPDATA") if os.environ.get(v)]
    if WIN:
        import winreg
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                c.append(Path(winreg.QueryValue(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe").strip('"')))
            except OSError:
                pass
    return next((str(p) for p in c if p.is_file()), None) or shutil.which("chrome")


def nova_window(url, first=False):
    """노바 전용 크롬 창으로 연다 (평소 쓰는 크롬과 설정·로그인이 따로다)"""
    import web
    chrome = find_chrome()
    if not chrome:
        webbrowser.open(url)
        return None
    args = [chrome, "--app=" + url, "--user-data-dir=" + str(DATA / "chrome"), "--start-maximized", "--no-first-run", "--no-default-browser-check", f"--remote-debugging-port={web.port()}"]
    if first:
        args += ["--autoplay-policy=no-user-gesture-required", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                 "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling"]
    return subprocess.Popen(args)


# ---------- 창 ----------
def windows():
    """보이는 창 목록, 맨 앞에 있는 것부터"""
    need_win()
    out = []

    def cb(h, _):
        n = U.GetWindowTextLengthW(h)
        if n and U.IsWindowVisible(h) and not U.GetWindowLongW(h, -20) & 0x80:
            hid = ctypes.c_int(0)
            if DWM:
                DWM.DwmGetWindowAttribute(V(h), 14, ctypes.byref(hid), 4)
            if not hid.value:
                b = ctypes.create_unicode_buffer(n + 1)
                U.GetWindowTextW(h, b, n + 1)
                out.append((h, b.value))
        return True
    U.EnumWindows(ENUM(cb), None)
    return [w for w in out if w[1] and w[1] != "Program Manager" and not w[1].startswith("NOVA")]


ALIAS = {"크롬": "chrome", "엣지": "edge", "카톡": "카카오톡|kakaotalk", "카카오톡": "카카오톡|kakaotalk", "브이에스코드": "visualstudiocode",
         "비주얼스튜디오코드": "visualstudiocode", "vs코드": "visualstudiocode", "vscode": "visualstudiocode", "캡컷": "capcut", "블렌더": "blender",
         "로블록스스튜디오": "robloxstudio", "로블록스": "roblox", "마야": "maya", "포토샵": "photoshop", "프리미어": "premiere", "애프터이펙트": "aftereffects",
         "디스코드": "discord", "스팀": "steam", "노션": "notion", "피그마": "figma", "안티그래비티": "antigravity", "클로드": "claude", "챗지피티": "chatgpt",
         "파워포인트": "powerpoint", "피피티": "powerpoint", "ppt": "powerpoint", "엑셀": "excel", "워드": "word", "한글": "한글|hwp", "스포티파이": "spotify", "줌": "zoom",
         "계산기": "계산기|calculator", "메모장": "메모장|notepad", "그림판": "그림판|paint", "설정": "설정|settings", "탐색기": "파일탐색기|fileexplorer",
         "작업관리자": "작업관리자|taskmanager", "카메라": "카메라|camera", "사진": "사진|photos", "시계": "시계|clock", "스토어": "store"}
BUILTIN = {"메모장": "notepad.exe", "계산기": "calc.exe", "그림판": "mspaint.exe", "탐색기": "explorer.exe", "파일탐색기": "explorer.exe", "작업관리자": "taskmgr.exe"}
APPS = None


def norm(s):
    return re.sub(r"[\s\-_.·]", "", s or "").lower()


def clean_app(q):
    return re.sub(r"\s*(앱|프로그램|어플|창)$", "", (q or "").strip()).strip()


def names_for(q):
    q = norm(q)
    return [n for n in dict.fromkeys([q, *ALIAS.get(q, q).split("|")]) if n]


def load_apps():
    global APPS
    try:
        a = json.loads(powershell("@(Get-StartApps) | ConvertTo-Json -Compress", 60) or "[]")
        a = [a] if isinstance(a, dict) else a
        APPS = [(x["Name"], x["AppID"]) for x in a if x.get("Name") and x.get("AppID") and not re.search(r"uninstall|제거|readme|https?://", x["Name"] + x["AppID"], re.I)]
    except (Oops, ValueError, KeyError, TypeError) as e:
        note("apps", type(e).__name__)
        APPS = []


def match_app(q, apps):
    best = None
    for name, ident in apps:
        n = norm(name)
        for w in names_for(q):
            s = 0 if n == w else 1 if n.startswith(w) else 2 if len(w) > 1 and w in n else None
            if s is not None and (best is None or (s, len(n)) < best[0]):
                best = ((s, len(n)), name, ident)
    return best and best[1:]


def open_app(q):
    need_win()
    q = clean_app(q)
    if not q:
        raise Oops("어떤 앱인지 못 들었어요")
    if not APPS:
        load_apps()
    hit = match_app(q, APPS or [])
    if hit:
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + hit[1]])
        return f"{hit[0]} 열었어요"
    if norm(q) in BUILTIN:
        subprocess.Popen([BUILTIN[norm(q)]])
        return f"{q} 열었어요"
    raise Oops(f"{q} 앱을 컴퓨터에서 못 찾았어요")


def find_window(q):
    q = clean_app(q)
    if not q:
        raise Oops("어떤 창인지 못 들었어요")
    for h, title in windows():
        if any(w in norm(title) for w in names_for(q)):
            return h, q
    raise Oops(f"열려 있는 {q} 창이 없어요")


def close_app(q):
    """창 하나에 '닫기'를 보낸다. 저장 안 한 내용이 있으면 그 앱이 직접 물어본다."""
    h, q = find_window(q)
    U.PostMessageW(h, 0x10, 0, 0)
    return f"{q} 창에 닫기를 눌렀어요"


def front(h):
    if U.IsIconic(h):
        U.ShowWindow(h, 9)
    for _ in range(3):
        tap(0x12)                                      # 윈도우가 창 전환을 허락하게 하는 알려진 방법
        U.SetForegroundWindow(h)
        time.sleep(.12)
        if U.GetForegroundWindow() == h:
            return True
    return False


def focus_app(q):
    h, q = find_window(q)
    if not front(h):
        raise Oops(f"{q} 창을 앞으로 못 가져왔어요. 작업 표시줄에서 눌러 주세요")
    return f"{q} 앞으로 가져왔어요"


def arrange(a):
    ws = windows()
    if not ws:
        raise Oops("열려 있는 창이 없어요")
    front(ws[0][0])
    time.sleep(.15)
    if a in ("left", "right"):
        tap(0x5B, 0x25 if a == "left" else 0x27)
        return f"창을 {'왼쪽' if a == 'left' else '오른쪽'}에 붙였어요"
    U.ShowWindow(ws[0][0], 3 if a == "max" else 6)
    return "창을 키웠어요" if a == "max" else "창을 내렸어요"


def open_apps():
    """열린 앱의 프로그램 이름만 (창 제목에는 사적인 내용이 있을 수 있어 쓰지 않는다)"""
    out = []
    for h, _ in windows()[:12] if WIN else []:
        pid, n, b = ctypes.c_ulong(0), ctypes.c_ulong(600), ctypes.create_unicode_buffer(600)
        U.GetWindowThreadProcessId(V(h), ctypes.byref(pid))
        p = K.OpenProcess(0x1000, False, pid.value)
        if p:
            if K.QueryFullProcessImageNameW(p, 0, b, ctypes.byref(n)):
                out.append(re.sub(r"\.exe$", "", b.value.rpartition("\\")[2], flags=re.I))
            K.CloseHandle(p)
    return list(dict.fromkeys(out))[:8]


def yt_windows():
    """노바가 연 유튜브 창만 (평소 크롬 창은 제목이 Chrome으로 끝난다)"""
    return [h for h, t in windows() if re.search(r"(^|\s)YouTube$", t)] if WIN else []


def close_yt():
    for h in yt_windows():
        U.PostMessageW(h, 0x10, 0, 0)


# ---------- 사이트·폴더 ----------
SITES = {"네이버": "https://www.naver.com", "구글": "https://www.google.com", "지메일": "https://mail.google.com", "네이버메일": "https://mail.naver.com",
         "인스타": "https://www.instagram.com", "인스타그램": "https://www.instagram.com", "틱톡": "https://www.tiktok.com", "넷플릭스": "https://www.netflix.com",
         "쿠팡": "https://www.coupang.com", "구글드라이브": "https://drive.google.com", "네이버지도": "https://map.naver.com", "챗지피티": "https://chatgpt.com",
         "제미나이": "https://gemini.google.com", "유튜브스튜디오": "https://studio.youtube.com", "깃허브": "https://github.com", "핀터레스트": "https://www.pinterest.com",
         "캔바": "https://www.canva.com", "치지직": "https://chzzk.naver.com", "네이버웹툰": "https://comic.naver.com", "웹툰": "https://comic.naver.com"}


def is_site(q):
    q = re.sub(r"(사이트|홈페이지)$", "", norm(q))
    return SITES.get(q)


def open_site(q):
    u = is_site(q)
    if not u and re.fullmatch(r"(https://)?([a-z0-9-]+\.)+[a-z]{2,}(/[^\s\"'<>]*)?", q.strip(), re.I):
        u = q.strip() if q.strip().lower().startswith("https://") else "https://" + q.strip()
    if not u:
        raise Oops(f"{q} 사이트 주소를 몰라요")
    webbrowser.open(u)
    return f"{q} 열었어요"


def web_search(q):
    q = q.strip()
    if not q:
        raise Oops("무엇을 검색할지 못 들었어요")
    webbrowser.open("https://search.naver.com/search.naver?query=" + urllib.parse.quote(q))
    return f"{q} 검색했어요"


FOLDERS = {"다운로드": "{374DE290-123F-4565-9164-39C4925E467B}", "바탕화면": "Desktop", "문서": "Personal", "사진": "My Pictures",
           "동영상": "My Video", "비디오": "My Video", "음악": "My Music"}


def folder(k):
    need_win()
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as h:
            return Path(os.path.expandvars(winreg.QueryValueEx(h, FOLDERS[k])[0]))
    except OSError:
        return Path.home() / {"다운로드": "Downloads", "바탕화면": "Desktop", "문서": "Documents", "사진": "Pictures", "음악": "Music"}.get(k, "Videos")


def open_folder(q):
    for k in FOLDERS:
        if k in norm(q):
            subprocess.Popen(["explorer.exe", str(folder(k))])
            return f"{k} 폴더 열었어요"
    raise Oops("다운로드, 바탕화면, 문서, 사진, 동영상, 음악 폴더만 열 수 있어요")


def memo(t):
    if not t.strip():
        raise Oops("메모할 내용을 못 들었어요")
    d = folder("문서") if WIN else DATA
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "노바 메모.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("[%Y-%m-%d %H:%M] ") + t.strip() + "\n")
    return "메모했어요. 문서 폴더의 노바 메모에 있어요"


# ---------- 소리·밝기·화면 ----------
def volume(a):
    a = str(a).strip().lower()
    if a in ("mute", "음소거"):
        tap(0xAD)
        return "음소거를 바꿨어요"
    m = re.search(r"\d+", a)
    if m:
        v = max(0, min(100, int(m.group())))
        for _ in range(50):
            tap(0xAE)
        for _ in range(round(v / 2)):
            tap(0xAF)
        return f"볼륨을 {v}에 맞췄어요"
    up = a in ("up", "올려", "크게")
    for _ in range(5):
        tap(0xAF if up else 0xAE)
    return "볼륨을 올렸어요" if up else "볼륨을 낮췄어요"


def brightness(a):
    a = str(a).strip().lower()
    m = re.search(r"\d+", a)
    want = str(max(5, min(100, int(m.group())))) if m else f"[Math]::Max(5,[Math]::Min(100,$c{'+' if a == 'up' else '-'}20))"
    try:
        v = powershell("$c=(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness|Select -First 1).CurrentBrightness;"
                       f"$n={want};Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods|Select -First 1|"
                       "Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]0;Brightness=[byte]$n}|Out-Null;$n").strip()
        if not v.isdigit():
            raise Oops("")
    except Oops:
        raise Oops("이 화면은 밝기를 바꿀 수 없어요")
    return f"밝기를 {v}에 맞췄어요"


def capture(path, small=False):
    p = str(path).replace("'", "''")
    save = ("$w=[Math]::Min(1440,$b.Width);$s=New-Object Drawing.Bitmap $i,$w,([int]($b.Height*$w/$b.Width));"
            f"$s.Save('{p}',[Drawing.Imaging.ImageFormat]::Jpeg)") if small else f"$i.Save('{p}')"
    powershell("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
               "Add-Type 'using System.Runtime.InteropServices;public class D{[DllImport(\"user32.dll\")]public static extern bool SetProcessDPIAware();}';"
               "[D]::SetProcessDPIAware()|Out-Null;$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds;$i=New-Object Drawing.Bitmap $b.Width,$b.Height;"
               "$g=[Drawing.Graphics]::FromImage($i);$g.CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size);" + save)
    if not Path(path).is_file():                       # 정말 저장됐는지 확인하고 말한다
        raise Oops("화면을 찍지 못했어요")


def screenshot():
    d = folder("사진") / "Nova"
    d.mkdir(parents=True, exist_ok=True)
    capture(d / time.strftime("화면_%Y%m%d_%H%M%S.png"))
    return "화면을 찍어서 사진 폴더의 Nova 안에 저장했어요"


# ---------- 클립보드·받아쓰기 ----------
def _clip_open():
    for _ in range(12):
        if U.OpenClipboard(None):
            return
        time.sleep(.05)
    raise Oops("다른 앱이 복사 기능을 쓰고 있어요")


def clip_get():
    need_win()
    _clip_open()
    try:
        h = U.GetClipboardData(13)
        p = K.GlobalLock(h) if h else None
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)
        finally:
            K.GlobalUnlock(h)
    finally:
        U.CloseClipboard()


def clip_set(t):
    need_win()
    raw = t.encode("utf-16-le") + b"\0\0"
    _clip_open()
    try:
        U.EmptyClipboard()
        h = K.GlobalAlloc(2, len(raw))
        p = K.GlobalLock(h)
        ctypes.memmove(p, raw, len(raw))
        K.GlobalUnlock(h)
        if not U.SetClipboardData(13, h):
            raise Oops("글자를 옮기지 못했어요")
    finally:
        U.CloseClipboard()


def type_text(t):
    """바로 전에 쓰던 창에 글자만 넣는다. 엔터는 절대 누르지 않으므로 메시지가 전송되지 않는다."""
    t = re.sub(r"[\x00-\x1f\x7f]+", " ", t).strip()
    if not t:
        raise Oops("무엇을 쓸지 못 들었어요")
    ws = [w for w in windows() if not U.IsIconic(w[0])]
    if not ws:
        raise Oops("글을 쓸 창이 없어요. 먼저 창을 열어 주세요")
    old = clip_get()
    clip_set(t)
    if not front(ws[0][0]):
        raise Oops("창을 앞으로 못 가져왔어요. 글은 복사해 뒀으니 붙여넣기 하면 돼요")
    time.sleep(.15)
    tap(0x11, 0x56)

    def back():
        time.sleep(1)
        try:
            if clip_get() == t:
                clip_set(old)
        except Oops:
            pass
    if old:
        threading.Thread(target=back, daemon=True).start()
    return "써 넣었어요"


# ---------- 컴퓨터 상태 ----------
class _Pow(ctypes.Structure):
    _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte), ("r", ctypes.c_ubyte), ("a", ctypes.c_ulong), ("b", ctypes.c_ulong)]


class _Mem(ctypes.Structure):
    _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ("tp", "ap", "tpf", "apf", "tv", "av", "ae")]


_last = None


def stats():
    """cpu·ram·disk·battery (%), 못 읽으면 None"""
    global _last
    s = {"cpu": None, "ram": None, "disk": None, "bat": None, "ac": False}
    try:
        u = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\" if WIN else "/")
        s["disk"] = round(u.used / u.total * 100)
    except OSError:
        pass
    if WIN:
        t = [ctypes.c_ulonglong() for _ in range(3)]
        if K.GetSystemTimes(*[ctypes.byref(x) for x in t]):
            now = (t[0].value, t[1].value + t[2].value)
            if _last and now[1] > _last[1]:
                s["cpu"] = max(0, min(100, round(100 * (1 - (now[0] - _last[0]) / (now[1] - _last[1])))))
            _last = now
        m = _Mem()
        m.n = ctypes.sizeof(m)
        if K.GlobalMemoryStatusEx(ctypes.byref(m)):
            s["ram"] = m.load
        p = _Pow()
        if K.GetSystemPowerStatus(ctypes.byref(p)) and p.pct <= 100:
            s["bat"], s["ac"] = p.pct, p.ac == 1
    return s


def battery():
    s = stats()
    if s["bat"] is None:
        raise Oops("배터리 정보를 못 읽었어요")
    return f"배터리는 {s['bat']}퍼센트" + ("이고 충전 중이에요" if s["ac"] else "예요")


def status_text(s):
    p = [f"{n} {s[k]}퍼센트" for n, k in (("시피유", "cpu"), ("메모리", "ram"), ("저장 공간", "disk"), ("배터리", "bat")) if s[k] is not None]
    if not p:
        raise Oops("컴퓨터 상태를 못 읽었어요")
    hot = "메모리가 빠듯해요. 안 쓰는 앱을 닫는 게 좋겠어요" if (s["ram"] or 0) >= 88 else "저장 공간이 거의 찼어요" if (s["disk"] or 0) >= 93 \
        else "배터리가 얼마 안 남았어요" if (s["bat"] or 100) <= 15 and not s["ac"] else "전부 안정적이에요"
    return ", ".join(p) + " 쓰는 중이에요. " + hot


def lock():
    need_win()
    U.LockWorkStation()
    return "화면 잠글게요"


def hotkey(on_press):
    """Ctrl+Alt+N 으로 어디서든 부르기"""
    if not WIN:
        return
    from ctypes import wintypes
    if not U.RegisterHotKey(None, 1, 0x4003, 0x4E):
        note("hotkey busy")
        return
    m = wintypes.MSG()
    while U.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
        if m.message == 0x312:
            on_press()


def shortcut(target, icon):
    q = lambda p: str(p).replace("'", "''")
    powershell(f"$l=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) '노바.lnk'));"
               f"$l.TargetPath='{q(target)}';$l.WorkingDirectory='{q(Path(target).parent)}';$l.IconLocation='{q(icon)}';$l.WindowStyle=7;$l.Save()")
    if not (folder("바탕화면") / "노바.lnk").is_file():
        raise Oops("아이콘을 만들지 못했어요")
    return "바탕화면에 노바 아이콘을 만들었어요"
