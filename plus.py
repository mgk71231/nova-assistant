# -*- coding: utf-8 -*-
"""더 똑똑한 손: 파일 찾기와 정리, 단축키, 창 나누기, 글 초안, 환율, 미세먼지. 지우기는 휴지통까지만, 그것도 물어본 뒤에"""
import ctypes, json, os, random, re, shutil, subprocess, time
from pathlib import Path
import body, info
from base import DATA, WIN, Ask, Oops, cached_fetch, josa, note

# ---------- 파일 찾기 ----------
KIND = {"피피티|ppt|파워포인트|발표 ?자료|슬라이드": "ppt pptx", "pdf|피디에프": "pdf", "한글 ?(?:파일|문서)|hwp": "hwp hwpx", "워드 ?(?:파일|문서)|docx?": "doc docx",
        "엑셀 ?(?:파일|문서)?|xlsx?|csv": "xls xlsx csv", "영상|동영상|비디오|mp4": "mp4 mov avi mkv webm", "사진|이미지|그림|png|jpg": "png jpg jpeg webp gif heic",
        "노래|음악|녹음|음성|mp3": "mp3 wav m4a flac ogg", "압축|zip": "zip 7z rar"}
OPEN = set("txt md pdf doc docx hwp hwpx ppt pptx xls xlsx csv png jpg jpeg webp gif heic bmp mp4 mov avi mkv webm mp3 wav m4a flac ogg blend psd ma mb".split())
SKIP = re.compile(r"^(\.|\$|node_modules$|__pycache__$|AppData$|System Volume Information$|Windows$|Program Files)", re.I)
FOUND = []


def roots():
    if not WIN:
        return [Path(p) for p in os.environ.get("NOVA_ROOTS", "").split(os.pathsep) if p]
    r = [body.folder(k) for k in ("바탕화면", "문서", "다운로드", "사진", "동영상", "음악")]
    bits = body.K.GetLogicalDrives()
    for i in range(3, 26):                             # D 드라이브부터 (USB 포함, 인터넷 드라이브와 CD는 빼고)
        d = f"{chr(65 + i)}:\\"
        if bits >> i & 1 and body.K.GetDriveTypeW(d) in (2, 3):
            r.append(Path(d))
    return [p for p in dict.fromkeys(r) if p.is_dir()]


def find_file(q):
    """이름에 말한 낱말이 들어간 파일을 최근 것부터"""
    x, ext = " " + re.sub(r"\s+", " ", q) + " ", set()
    for k, v in KIND.items():
        if re.search(k, x, re.I):
            ext |= set(v.split())
            x = re.sub(k, " ", x, flags=re.I)
    recent = re.search(r"최근|방금|마지막|새로|오늘|어제", x)
    x = re.sub(r"파일|문서|최근에?|방금|마지막(으로|에)?|새로|오늘|어제|지난번에?|저번에?|내가|내 |받은|저장한|만든|작업한|다운 ?받은|다운로드한|찍은|있는|하던|했던|관련된?|들어간|이름|찾아|줘|좀 | 거 | 것 ", " ", x)
    words = [w for w in (body.norm(re.sub(r"(이라는|라는|을|를|의)$", "", w)) for w in x.split()) if w]
    if not words and not ext and not recent:
        raise Oops("어떤 파일인지 못 들었어요. 이름에 들어간 낱말을 말해 주세요")
    hit, end, seen, cut = [], time.time() + 6, set(), False
    for root in roots():
        for d, ds, fs in os.walk(root):
            if time.time() > end:
                cut = True
                break
            ds[:] = [s for s in ds if not SKIP.match(s)]
            near = body.norm(os.path.basename(d))
            for f in fs:
                e = f.rpartition(".")[2].lower()
                if f[0] in ".~$" or ext and e not in ext or e in ("ini", "lnk", "tmp", "crdownload"):
                    continue
                n, p = body.norm(f), os.path.join(d, f)
                if p in seen or not all(w in n or w in near for w in words):
                    continue
                seen.add(p)
                try:
                    hit.append((sum(w in n for w in words), os.path.getmtime(p), p))
                except OSError:
                    pass
        if cut:
            break
    hit.sort(reverse=True)
    if not hit:
        FOUND.clear()
        raise Oops("그런 파일을 못 찾았어요" + (". 파일이 많아서 다 보지는 못했어요" if cut else ". 이름에 들어간 다른 낱말로 말해 주세요"))
    FOUND[:] = [h[2] for h in hit[:6]]
    day = lambda t: time.strftime("%m월 %d일", time.localtime(t))
    ui = [{"name": os.path.basename(p), "dir": os.path.basename(os.path.dirname(p)) or p[:3], "day": day(m)} for _, m, p in hit[:6]]
    n = len(ui)
    return (f"찾았어요. {ui[0]['name'].rpartition('.')[0] or ui[0]['name']}. 열어 드릴까요?" if n == 1 else f"{n}개 찾았어요. 몇 번 열까요?"), [{"files": ui}]


def open_file(x):
    m = re.search(r"\d+", str(x))
    i = int(m.group()) - 1 if m else 0
    if not FOUND:
        raise Oops("먼저 어떤 파일을 찾을지 말해 주세요")
    if not 0 <= i < len(FOUND):
        raise Oops(f"목록에는 {len(FOUND)}번까지 있어요")
    p = FOUND[i]
    if not os.path.isfile(p):
        raise Oops("그 파일이 지금은 없어요. USB가 빠졌는지 봐 주세요")
    body.need_win()
    if re.search(r"폴더|위치", str(x)) or p.rpartition(".")[2].lower() not in OPEN:   # 실행 파일은 절대 직접 켜지 않는다
        subprocess.Popen(f'explorer.exe /select,"{p}"')
        return "그 파일이 있는 폴더를 열었어요"
    os.startfile(p)
    return "열었어요"


# ---------- 파일 정리 ----------
JOURNAL = [lambda moves: None]                         # 되돌릴 수 있게 적어 두는 함수 (mind가 넣어 준다)
WANT = ["", 0.0]                                       # 여러 개를 찾았을 때 다음 번호로 할 일


def one_file(x):
    """'2'나 '과제 피피티' -> 파일 하나. 여러 개면 목록을 띄우고 None"""
    m = re.fullmatch(r"(\d+) ?번?", x.strip())
    if not m:
        find_file(x)
        if len(FOUND) > 1:
            return None
    i = int(m[1]) - 1 if m else 0
    if not FOUND:
        raise Oops("먼저 어떤 파일인지 말해 주세요")
    if not 0 <= i < len(FOUND):
        raise Oops(f"목록에는 {len(FOUND)}번까지 있어요")
    if not os.path.isfile(FOUND[i]):
        raise Oops("그 파일이 지금은 없어요")
    return Path(FOUND[i])


def which(todo):
    WANT[:] = [todo, time.time()]
    n = len(FOUND)
    ui = [{"name": os.path.basename(p), "dir": os.path.basename(os.path.dirname(p)) or p[:3], "day": time.strftime("%m월 %d일", time.localtime(os.path.getmtime(p)))} for p in FOUND]
    return f"{n}개 있어요. 몇 번이에요?", [{"files": ui}]


class _Op(ctypes.Structure):
    _fields_ = [("h", ctypes.c_void_p), ("f", ctypes.c_uint), ("a", ctypes.c_wchar_p), ("b", ctypes.c_wchar_p), ("flags", ctypes.c_ushort), ("stop", ctypes.c_int), ("m", ctypes.c_void_p), ("t", ctypes.c_wchar_p)]


def recycle(p):
    """휴지통으로 보낸다. 휴지통이 없는 USB나 인터넷 드라이브의 파일은 손대지 않는다"""
    p = os.path.abspath(p)
    if not WIN:
        raise Oops("이 기능은 윈도우에서만 돼요")
    if p.startswith("\\\\") or body.K.GetDriveTypeW(p[:3]) != 3:
        raise Oops("USB나 인터넷 드라이브에는 휴지통이 없어서 지우면 되살릴 수 없어요. 그건 직접 지워 주세요")
    buf = ctypes.create_unicode_buffer(p + "\0\0", len(p) + 2)
    op = _Op(f=3, a=ctypes.cast(buf, ctypes.c_wchar_p), flags=0x40 | 0x10 | 0x400 | 0x4 | 0x4000)
    f = ctypes.windll.shell32.SHFileOperationW
    f.argtypes = [ctypes.POINTER(_Op)]
    r = f(ctypes.byref(op))
    if r or op.stop or os.path.exists(p):
        note("recycle", r, op.stop)
        raise Oops("휴지통에 넣지 못했어요. 다른 앱에서 열려 있는지 봐 주세요")


def trash(x):
    p = one_file(x)
    if not p:
        return which("trash")

    def go():
        recycle(p)
        FOUND.clear()
        return "휴지통에 넣었어요. 되살리려면 휴지통에서 복원하면 돼요"
    raise Ask(f"{p.name}, 휴지통에 넣을까요?", go)


def place(k):
    k = re.sub(r"\s*(폴더|안|쪽)?(으로|로|에)?$", "", k.strip())
    k = next((f for f in ("바탕화면", "다운로드", "문서", "사진", "동영상", "음악") if f in k), "") or k
    try:
        d = body.folder(k) if k in ("바탕화면", "다운로드", "문서", "사진", "동영상", "음악") else None
    except (KeyError, Oops):
        d = None
    if not d:                                          # 바탕화면이나 문서 안에 있는 폴더 이름
        for r in roots()[:6]:
            for c in r.iterdir():
                if c.is_dir() and body.norm(c.name) == body.norm(k):
                    return c
        raise Oops(f"{k} 폴더를 못 찾았어요")
    return d


def free(p):
    """같은 이름이 있으면 덮어쓰지 않고 번호를 붙인다"""
    q, i = p, 2
    while q.exists():
        q = p.with_name(f"{p.stem} ({i}){p.suffix}")
        i += 1
    return q


def carry(x, copy=False):
    """'2|바탕화면': 옮기거나 복사하기"""
    who, _, to = x.partition("|")
    d = place(to)
    p = one_file(who)
    if not p:
        return which(("copy|" if copy else "move|") + to)
    if p.parent == d and not copy:
        return "이미 거기 있어요"
    q = free(d / p.name)
    try:
        shutil.copy2(p, q) if copy else shutil.move(str(p), str(q))
        if not copy:
            JOURNAL[0]([(p, q)])
    except OSError as e:
        note("carry", type(e).__name__, e)
        raise Oops("파일이 열려 있거나 권한이 없어서 못 했어요")
    if not copy:
        FOUND[:] = [str(q) if f == str(p) else f for f in FOUND]
    return f"{next((f for f in ('바탕화면', '다운로드', '문서', '사진', '동영상', '음악') if f in to), d.name)} 폴더로 " + ("복사했어요" if copy else "옮겼어요")


BADNAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def rename(x):
    who, _, new = x.partition("|")
    new = BADNAME.sub(" ", new).strip(" .")[:100]
    if not new:
        raise Oops("새 이름을 못 들었어요")
    p = one_file(who)
    if not p:
        return which("rename|" + new)
    if new.lower().endswith(p.suffix.lower()):         # 확장자는 그대로 둔다
        new = new[:len(new) - len(p.suffix)] if p.suffix else new
    q = free(p.with_name(new + p.suffix))
    try:
        p.rename(q)
        JOURNAL[0]([(p, q)])
    except OSError as e:
        note("rename", type(e).__name__, e)
        raise Oops("파일이 열려 있어서 이름을 못 바꿨어요")
    FOUND[:] = [str(q) if f == str(p) else f for f in FOUND]
    return f"이름을 {q.stem}{'로' if (ord(q.stem[-1]) - 0xAC00) % 28 in (0, 8) or not '가' <= q.stem[-1] <= '힣' else '으로'} 바꿨어요"


def new_folder(x):
    name, _, at = x.partition("|")
    name = BADNAME.sub(" ", name).strip(" .")[:60] or "새 폴더"
    d = place(at or "바탕화면") / name
    if d.exists():
        raise Oops("같은 이름의 폴더가 이미 있어요")
    d.mkdir()
    return f"{josa(name, '이라는', '라는')} 폴더를 만들었어요"


# ---------- 단축키 ----------
C, S, A = 0x11, 0x10, 0x12
KEYS = {"새 탭": (C, 0x54), "탭 닫기": (C, 0x57), "닫은 탭 열기": (C, S, 0x54), "다음 탭": (C, 0x09), "이전 탭": (C, S, 0x09), "새로고침": (0x74,), "뒤로": (A, 0x25), "앞으로": (A, 0x27),
        "복사": (C, 0x43), "붙여넣기": (C, 0x56), "되돌리기": (C, 0x5A), "다시 실행": (C, 0x59), "저장": (C, 0x53), "확대": (C, 0xBB), "축소": (C, 0xBD),
        "아래로": (0x22,), "위로": (0x21,), "맨 위": (C, 0x24), "맨 아래": (C, 0x23),
        "탭": (0x09,), "이스케이프": (0x1B,), "스페이스": (0x20,), "한 글자 지우기": (0x08,), "전체 선택": (C, 0x41), "잘라내기": (C, 0x58), "찾기": (C, 0x46), "새 창": (C, 0x4E),
        "왼쪽": (0x25,), "위쪽": (0x26,), "오른쪽": (0x27,), "아래쪽": (0x28,), "다른 이름으로 저장": (C, S, 0x53),
        "시작 메뉴": (0x5B,), "작업 보기": (0x5B, 0x09), "창 전환": (A, 0x09), "윈도우 검색": (0x5B, 0x53), "알림 센터": (0x5B, 0x4E), "빠른 설정": (0x5B, 0x41), "옆 모니터로": (0x5B, S, 0x27)}
SYS = ("시작 메뉴", "작업 보기", "창 전환", "윈도우 검색", "알림 센터", "빠른 설정")
WEB = ("새 탭", "탭 닫기", "닫은 탭 열기", "다음 탭", "이전 탭", "새로고침", "뒤로", "앞으로")


def press(k):
    if k not in KEYS:
        raise Oops("그 단축키는 몰라요")
    if k in SYS:
        body.tap(*KEYS[k])
        return "네"
    ws = [w for w in body.windows() if not body.U.IsIconic(w[0])]
    if k in WEB:                                       # 다른 앱 창이 엉뚱하게 닫히지 않게 인터넷 창에서만
        ws = [w for w in ws if re.search(r"(Chrome|Edge|Whale|웨일|Firefox)$", w[1])]
    if not ws:
        raise Oops("인터넷 창이 안 열려 있어요" if k in WEB else "열려 있는 창이 없어요")
    if not body.front(ws[0][0]):
        raise Oops("창을 앞으로 못 가져왔어요")
    time.sleep(.12)
    body.tap(*KEYS[k])
    return {"저장": "저장을 눌렀어요", "복사": "복사했어요", "붙여넣기": "붙여 넣었어요", "되돌리기": "되돌렸어요", "탭 닫기": "탭 닫았어요"}.get(k, "네")


def split_two(x):
    a, _, b = x.partition("|")
    if not a.strip() or not b.strip():
        raise Oops("어떤 창 두 개를 나눌지 말해 주세요. 예를 들면 크롬이랑 메모장 반반으로 해줘")
    h = [body.find_window(q)[0] for q in (a, b)]
    if h[0] == h[1]:
        raise Oops("서로 다른 창 두 개를 말해 주세요")
    r = (ctypes.c_long * 4)()
    body.U.SystemParametersInfoW(0x30, 0, r, 0)
    w = (r[2] - r[0]) // 2
    for i, z in enumerate(h):
        body.U.ShowWindow(z, 9)
        body.U.MoveWindow(z, r[0] + i * w, r[1], w, r[3] - r[1], True)
        body.front(z)
    return f"{josa(a.strip(), '과', '와')} {josa(b.strip(), '을', '를')} 반반으로 나눴어요"


PAGES = {"블루투스": "bluetooth", "와이파이": "network-wifi", "인터넷": "network", "디스플레이": "display", "화면": "display", "소리": "sound", "알림": "notifications", "배터리": "batterysaver",
         "마우스": "mousetouchpad", "키보드": "keyboard", "프린터": "printers", "업데이트": "windowsupdate", "저장소": "storagesense", "배경": "personalization-background", "개인 정보": "privacy", "야간": "nightlight"}


def open_settings(x):
    body.need_win()
    k = next((k for k in PAGES if body.norm(k) in body.norm(x)), "")
    os.startfile("ms-settings:" + PAGES.get(k, ""))
    return (k + " " if k else "윈도우 ") + "설정을 열었어요"


def hogs():
    out = body.powershell("Get-Process|Group-Object ProcessName|ForEach-Object{[pscustomobject]@{n=$_.Name;m=($_.Group|Measure-Object WorkingSet64 -Sum).Sum}}|Sort-Object m -Descending|"
                          "Select-Object -First 3|ForEach-Object{$_.n+'='+[math]::Round($_.m/1MB)}")
    p = re.findall(r"(.+)=(\d+)", out)
    if not p:
        raise Oops("어떤 앱이 많이 쓰는지 못 읽었어요")
    size = lambda m: f"{m / 1024:.1f}기가" if m >= 1000 else f"{m}메가"
    return "메모리를 많이 쓰는 건 " + ", ".join(f"{n.strip()} {size(int(m))}" for n, m in p) + "예요"


# ---------- 바깥 정보 ----------
COIN = {"달러": "USD", "불": "USD", "엔": "JPY", "엔화": "JPY", "유로": "EUR", "위안": "CNY", "파운드": "GBP", "바트": "THB", "동": "VND", "대만달러": "TWD", "홍콩달러": "HKD"}


def money(x):
    m = re.search(r"([\d,.]+)? ?(만|천|백)? ?(대만 ?달러|홍콩 ?달러|달러|엔화|엔|유로|위안|파운드|바트|동)", x)
    if not m:
        raise Oops("어떤 돈인지 못 알아들었어요. 예를 들면 100달러 얼마야라고 해 주세요")
    n = float((m[1] or "").replace(",", "").strip(".") or 1) * {"만": 1e4, "천": 1e3, "백": 100}.get(m[2], 1)
    code = COIN[m[3].replace(" ", "")]
    try:
        r = info.cached("money", 21600, lambda: json.loads(cached_fetch("https://open.er-api.com/v6/latest/USD"))["rates"])
        won = n * r["KRW"] / r[code]
    except Exception as e:
        note("money", type(e).__name__, e)
        raise Oops("환율을 못 가져왔어요")
    return f"{f'{n:,.2f}'.rstrip('0').rstrip('.')}{josa(m[3], '은', '는')} 약 {won:,.0f}원이에요. 은행에서 바꾸는 값은 조금 달라요"


def air(city):
    try:
        la, lo = info.place(city)
        c = info.cached("air" + city, 1800, lambda: json.loads(cached_fetch(f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={la}&longitude={lo}&current=pm10,pm2_5&timezone=Asia%2FSeoul"))["current"])
        a, b = float(c["pm10"]), float(c["pm2_5"])
    except Oops:
        raise
    except Exception as e:
        note("air", type(e).__name__, e)
        raise Oops("미세먼지 정보를 못 가져왔어요")
    g = lambda v, t: next((i for i, k in enumerate(t) if v <= k), 3)
    i, j = g(a, (30, 80, 150)), g(b, (15, 35, 75))
    n = ("좋음", "보통", "나쁨", "매우 나쁨")
    return f"{city} 미세먼지는 {n[i]}, 초미세먼지는 {n[j]}이에요. " + ("마스크를 쓰는 게 좋겠어요" if max(i, j) >= 2 else "마스크는 없어도 괜찮아요")


# ---------- 글 초안 ----------
def save_draft(ask, text):
    d = (body.folder("문서") if WIN else DATA) / "노바 글"
    d.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f.]+', " ", ask).strip()[:30].strip() or "초안"
    f = d / f"{name} {time.strftime('%m%d %H%M%S')}.txt"
    f.write_text(text.strip() + "\n", "utf-8-sig")
    if WIN:
        try:
            body.clip_set(text.strip())
        except Oops:
            pass
        subprocess.Popen(["notepad.exe", str(f)])
    return "초안을 써서 메모장에 띄웠어요. 복사도 해 뒀으니 붙여넣기만 하면 돼요"


# ---------- 소소한 것 ----------
_sw = [0.0]


def stopwatch(x):
    if x == "start":
        _sw[0] = time.time()
        return "스톱워치 시작했어요"
    if not _sw[0]:
        raise Oops("스톱워치를 아직 안 켰어요")
    s = int(time.time() - _sw[0])
    if x == "stop":
        _sw[0] = 0.0
    return " ".join(f"{v}{u}" for v, u in ((s // 3600, "시간"), (s % 3600 // 60, "분"), (s % 60, "초")) if v or u == "초" and s < 60) + (" 걸렸어요" if x == "stop" else " 지났어요")


def pick(x):
    p = [re.sub(r"(이?랑|하고|과|와)$", "", w.strip()).strip() for w in re.split(r"[,|]| 아니면 |(?<=\S)(?:이랑|랑|하고) ", x)]
    p = [w for w in p if w]
    if len(p) < 2:
        raise Oops("고를 것을 두 개 이상 말해 주세요")
    w = random.choice(p)
    return f"{w}{'으로' if (ord(w[-1]) - 0xAC00) % 28 not in (0, 8) and 0xAC00 <= ord(w[-1]) <= 0xD7A3 else '로'} 하세요. 제 감이에요"


_nudged = set()


def nudge(s):
    """먼저 말 걸기: 배터리가 얼마 안 남았을 때 한 번씩만"""
    if s["bat"] is None or s["ac"] or s["bat"] > 25:
        _nudged.clear()
        return ""
    for lim in (7, 15):
        if s["bat"] <= lim:
            if lim in _nudged:
                return ""
            _nudged.update({lim, 15})
            return f"배터리가 {s['bat']}퍼센트 남았어요. 충전기를 꽂아 주세요"
    return ""
