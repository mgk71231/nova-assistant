# -*- coding: utf-8 -*-
"""알아서 챙기기: 먼저 말 걸기, 습관 기억, 폴더 정리와 되돌리기, 조사 임무. 습관은 이 컴퓨터에만 남는다"""
import ctypes, datetime as dt, html, json, os, re, shutil, threading, time, urllib.parse
from pathlib import Path
import body, info, plus
from base import DATA, LOCK, WIN, Ask, Oops, _read, _write, conf, fetch, note, store

OFFER = [None]                                         # mind가 넣어 준다: 물어보고 '응'이면 하기
_said, _s = {}, {"last": 0.0, "work": time.time(), "away": 0.0, "born": time.time(), "ram": 0, "dl": None, "keep": []}


class _Last(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint), ("t", ctypes.c_uint)]


def idle():
    """키보드와 마우스를 안 만진 시간(초)"""
    if not WIN:
        return 0
    x = _Last(8, 0)
    if not body.U.GetLastInputInfo(ctypes.byref(x)):
        return 0
    return ((body.K.GetTickCount() - x.t) & 0xFFFFFFFF) / 1000


def once(k, hours=20):
    if time.time() - _said.get(k, 0) < hours * 3600:
        return False
    _said[k] = time.time()
    return True


PART = re.compile(r"\.(crdownload|tmp|part|partial|download)$|^~|^\.", re.I)


def downloads():
    """새로 다 받아진 파일 이름. 처음 볼 때는 외우기만 한다"""
    try:
        d = body.folder("다운로드") if WIN else Path(os.environ["NOVA_DL"])
        now = {e.name: (e.stat().st_size, e.stat().st_mtime) for e in os.scandir(d) if e.is_file() and not PART.search(e.name)}
    except (OSError, KeyError, Oops):
        return []
    old, _s["dl"] = _s["dl"], now
    if old is None:
        return []
    new = _s.setdefault("fresh", {})
    for n, v in now.items():
        if n not in old and time.time() - v[1] < 600:
            new[n] = v
    done = [n for n, v in new.items() if now.get(n) and now[n][0] == v[0] and now[n][0] > 0 and time.time() - now[n][1] > 2]
    for n in list(new):
        if n in done or n not in now:
            new.pop(n)
        else:
            new[n] = now[n]
    return [str(d / n) for n in done]


def tip(s, busy=False):
    """1초마다 불린다. 지금 먼저 할 말이 있으면 -> {'tip': 말, 'ask': 대답을 기다리나}"""
    t, now, c = time.time(), dt.datetime.now(), conf()
    if not c["tips"]:
        return None
    urgent = plus.nudge(s)
    if urgent:
        return {"tip": urgent}
    for a in store()["alarms"]:                        # 10분 전에 미리
        left = a["at"] - t
        if 0 < left <= 600 and not a.get("do") and not a.get("timer") and a["id"] not in _said and t - _s["born"] > 5:
            _said[a["id"]] = t
            if left > 240 and t - a.get("made", 0) > 1800:
                return {"tip": f"{round(left / 60)}분 뒤에 {a['text']}, 잊지 않으셨죠?"}
    if int(t) % 3:
        return None
    gone = idle()
    if gone > 900:
        _s["away"] = max(_s["away"], gone)
        _s["work"] = t
    got = downloads()
    if got:
        _s["keep"] += got
    if gone > 60 or busy or any(a.get("text", "").startswith("집중 끝") for a in store()["alarms"]):
        return None                                    # 자리에 없거나 집중하는 중이면 조용히
    if _s["away"] > 3600:
        away, _s["away"] = _s["away"], 0
        n, _s["keep"] = len(_s["keep"]), []
        _s["last"] = t
        h = f"{int(away // 3600)}시간" if away < 36000 else "한참"
        return {"tip": f"돌아오셨네요. {h} 만이에요" + (f". 그동안 파일 {n}개를 다 받았어요" if n else "")}
    _s["away"] = 0
    if _s["keep"]:
        f, _s["keep"] = _s["keep"], []
        _s["last"] = t
        plus.FOUND[:] = f[-6:]
        name = Path(f[-1]).stem[:28]
        if len(f) > 1:
            return {"tip": f"파일 {len(f)}개를 다 받았어요"}
        if f[0].rpartition(".")[2].lower() in plus.OPEN:
            return OFFER[0](f"{name}, 다 받았어요. 열까요?", lambda: plus.open_file("1"))
        return {"tip": f"{name}, 다 받았어요"}
    if t - _s["last"] < 240:                           # 자주 말 걸면 귀찮다
        return None
    say = None
    w = info._cache.get("w" + c["city"], (0, None))[1]
    if 6 <= now.hour < 12 and w and w["days"][0]["rain"] >= 60 and t - _s["born"] > 300 and once("rain"):
        say = f"오늘 {'눈' if w['days'][0]['sky'] == '눈' else '비'} 올 확률이 {w['days'][0]['rain']}퍼센트예요. 나가시면 우산 챙기세요"
    elif t - _s["work"] > 5400 and once("rest", 1.5):
        _s["work"] = t
        say = "한 시간 반째 쉬지 않고 계세요. 잠깐 일어나서 눈 좀 쉬게 해 주세요"
    elif s.get("bat") == 100 and s.get("ac") and t - _s["born"] > 1800 and once("full", 24):
        say = "배터리가 다 찼어요. 충전기를 빼셔도 돼요"
    elif 1 <= now.hour < 5 and t - _s["born"] > 600 and once("late"):
        say = f"벌써 새벽 {now.hour}시예요. 오늘은 이만하고 주무시는 게 어때요"
    elif s.get("disk") and s["disk"] >= 95 and once("disk", 48):
        say = "저장 공간이 거의 찼어요. 다운로드 폴더 정리해줘라고 하시면 도와드릴게요"
    _s["ram"] = _s["ram"] + 1 if (s.get("ram") or 0) >= 93 else 0
    if not say and _s["ram"] > 40 and once("ram", 3):
        _s["last"] = t
        return OFFER[0]("메모리가 거의 다 찼어요. 뭐가 많이 쓰는지 볼까요?", plus.hogs)
    if not say and t - _s["born"] > 25 and once("habit", 5):
        h = usual()
        if h:
            _s["last"] = t
            return OFFER[0](f"이 시간엔 보통 {h[0]['say']}. 지금 할까요?", lambda: DO[0](h[:1]))
    if say:
        _s["last"] = t
        return {"tip": say}
    return None


# ---------- 습관 ----------
KEEP = {"open_app": "{} 여시더라고요", "open_site": "{} 들어가시더라고요", "youtube_play": "{} 들으시더라고요", "routine": "{} 켜시더라고요", "news": "뉴스를 들으시더라고요", "briefing": "브리핑을 들으시더라고요"}
DO = [None]


def learn(t, x):
    """시킨 일을 시간대와 함께 적어 둔다 (앱 이름과 검색어 정도만)"""
    if t not in KEEP or len(x) > 40 or not conf()["tips"]:
        return
    with LOCK:
        h = _read("habits.json", {"l": []})
        h["l"] = (h["l"] + [[int(time.time()), t, x]])[-400:]
        _write("habits.json", h)


def usual(days=21, need=3):
    """이맘때 자주 하던 일. 서로 다른 날에 3번 이상, 오늘 아직 안 한 것만"""
    now, c = dt.datetime.now(), {}
    for at, t, x in _read("habits.json", {"l": []})["l"]:
        d = dt.datetime.fromtimestamp(at)
        gap = abs((d.hour * 60 + d.minute) - (now.hour * 60 + now.minute))
        if (now - d).days < days and min(gap, 1440 - gap) <= 75:
            c.setdefault((t, x), set()).add(d.date())
    good = sorted(((len(v), k) for k, v in c.items() if len(v) >= need and now.date() not in v), reverse=True)
    return [{"type": t, "arg": x, "say": KEEP[t].format(_obj(x))} for _, (t, x) in good[:3]]


def _obj(x):
    from base import josa
    return josa(x, "을", "를") if x else ""


def routine_now():
    h = usual(need=2)
    if not h:
        raise Oops("아직 이 시간대의 습관을 잘 몰라요. 며칠 같이 지내면 알게 될 거예요")
    return h


def habits(x=""):
    if x == "clear":
        with LOCK:
            _write("habits.json", {"l": []})
        return "기억해 둔 습관을 모두 지웠어요"
    c = {}
    for at, t, a in _read("habits.json", {"l": []})["l"]:
        c.setdefault((t, a), []).append(dt.datetime.fromtimestamp(at).hour)
    top = sorted(c.items(), key=lambda k: -len(k[1]))[:3]
    if not top or len(top[0][1]) < 2:
        return "아직 눈에 띄는 습관은 없어요. 시키신 앱과 노래만 이 컴퓨터에 적어 두고 있어요"
    return "자주 하시는 건 " + ", ".join(f"{sorted(h)[len(h) // 2]}시쯤 {a or {'news': '뉴스', 'briefing': '브리핑'}.get(t, '')} {len(h)}번" for (t, a), h in top) + "이에요"


# ---------- 되돌리기 ----------
def journal(moves, made=()):
    _write("undo.json", {"at": time.time(), "moves": [[str(a), str(b)] for a, b in moves], "made": [str(m) for m in made]})


def can_undo(sec=600):
    j = _read("undo.json", {})
    return bool(j.get("moves") or j.get("made")) and time.time() - j.get("at", 0) < sec


def undo():
    j = _read("undo.json", {})
    if not j.get("moves") and not j.get("made"):
        raise Oops("되돌릴 파일 정리가 없어요")
    n = bad = 0
    for a, b in reversed(j["moves"]):
        a, b = Path(a), Path(b)
        try:
            if not b.exists() or a.exists():
                bad += 1
                continue
            a.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(b), str(a))
            n += 1
        except OSError:
            bad += 1
    for m in j.get("made", []):
        try:
            os.rmdir(m)                                # 비어 있을 때만 지워진다
        except OSError:
            pass
    _write("undo.json", {})
    return f"파일 {n}개를 원래 자리로 돌렸어요" + (f". {bad}개는 자리가 바뀌어서 그대로 뒀어요" if bad else "")


# ---------- 폴더 정리 ----------
SORT = {"사진": "png jpg jpeg webp gif heic bmp svg", "영상": "mp4 mov avi mkv webm", "음악": "mp3 wav m4a flac ogg", "문서": "pdf doc docx hwp hwpx ppt pptx xls xlsx csv txt md", "압축 파일": "zip 7z rar tar gz", "설치 파일": "exe msi msix apk dmg"}


def tidy(x):
    k = next((f for f in ("다운로드", "바탕화면", "문서", "사진") if f in re.sub(r"\s", "", x)), "다운로드")
    d = body.folder(k) if WIN else Path(os.environ["NOVA_DL"])
    kind = {e: n for n, v in SORT.items() for e in v.split()}
    plan = []
    for e in os.scandir(d):
        ext = e.name.rpartition(".")[2].lower()
        if e.is_file() and not PART.search(e.name) and ext in kind and time.time() - e.stat().st_mtime > 300:
            plan.append((Path(e.path), d / kind[ext]))
    if len(plan) < 2:
        raise Oops(f"{k} 폴더는 이미 깔끔해요")
    c = {}
    for _, to in plan:
        c[to.name] = c.get(to.name, 0) + 1

    def go():
        moves, made = [], []
        for p, to in plan:
            try:
                if not to.exists():
                    to.mkdir()
                    made.append(to)
                q = plus.free(to / p.name)
                shutil.move(str(p), str(q))
                moves.append((p, q))
            except OSError as e:
                note("tidy", type(e).__name__)
        journal(moves, made)
        return f"파일 {len(moves)}개를 정리했어요. 마음에 안 들면 파일 되돌려줘라고 해 주세요"
    top = sorted(c.items(), key=lambda v: -v[1])
    raise Ask(f"{k} 폴더의 파일 {len(plan)}개를 " + ", ".join(f"{n} {m}개" for n, m in top[:3]) + (" 등" if len(top) > 3 else "") + f"{'으' if len(top) > 3 else ''}로 나눠 담을까요?" + (" 캡컷 같은 앱에서 편집 중인 영상이면 연결이 끊길 수 있어요" if "영상" in c else ""), go)


# ---------- 조사 임무 ----------
MISSION = {"on": False, "say": ""}
WRITE = [None]                                         # mind가 넣어 준다: 자료를 글로 정리하는 함수


def pages(q):
    d = json.loads(fetch("https://ko.wikipedia.org/w/api.php?action=query&format=json&prop=extracts%7Cinfo&inprop=url&explaintext=1&exintro=1&exlimit=6&generator=search&gsrlimit=6&gsrsearch=" + urllib.parse.quote(q),
                         headers={"User-Agent": "NovaPersonalAssistant/4 (personal desktop use)"}, timeout=8))
    v = sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    return [{"t": p["title"], "x": (p.get("extract") or "")[:1400], "u": p.get("fullurl", "")} for p in v if len(p.get("extract") or "") > 60][:5]


def research(q):
    q = re.sub(r"\s+", " ", q).strip()[:60]
    if not q:
        raise Oops("무엇을 조사할지 못 들었어요")
    if not conf()["key"]:
        raise Oops("조사하려면 설정에서 구글 키를 넣어 주세요")
    if MISSION["on"]:
        raise Oops("앞의 조사를 아직 하고 있어요")
    MISSION.update(on=True, say=f"{q} 자료 찾는 중")

    def job():
        try:
            try:
                wiki = pages(q)
            except (OSError, ValueError, KeyError) as e:
                note("pages", type(e).__name__)
                wiki = []
            try:
                news = info.news(q)[:6]
            except Oops:
                news = []
            if not wiki and not news:
                raise Oops(f"{q} 자료를 못 찾았어요")
            MISSION["say"] = f"{q} 정리하는 중"
            src = "\n\n".join(f"[{i + 1}] 위키백과 '{p['t']}': {p['x']}" for i, p in enumerate(wiki)) + "\n\n뉴스 제목:\n" + "\n".join(f"[{len(wiki) + i + 1}] {n['t']} ({n['by']})" for i, n in enumerate(news))
            r = json.loads(re.search(r"\{.*\}", WRITE[0](q, src), re.S)[0])
            f = report(q, r, wiki, news)
            MISSION.update(on=False, say="")
            body.nova_window(f.as_uri())
            _s["done"] = f"{q} 조사를 마쳤어요. {str(r.get('one') or '')[:120]}"
        except Exception as e:
            note("research", type(e).__name__, e)
            _s["done"] = str(e) if isinstance(e, Oops) else f"{q} 조사를 끝내지 못했어요. 잠시 뒤에 다시 말해 주세요"
        finally:
            MISSION.update(on=False, say="")
    threading.Thread(target=job, daemon=True).start()
    return f"{q}, 조사해 볼게요. 다 되면 알려 드릴게요"


def finished():
    s, _s["done"] = _s.get("done"), None
    return {"tip": s} if s else None


def report(q, r, wiki, news):
    e = lambda s: html.escape(re.sub(r"\s+", " ", str(s or "")).strip())
    n = len(wiki)

    def cite(s):
        return re.sub(r"\[(\d+)\]", lambda m: f'<a class="c" href="#s{m[1]}">{m[1]}</a>' if 0 < int(m[1]) <= n + len(news) else "", e(s))
    parts = "".join(f"<section><h2>{e(p.get('title'))}</h2>" + "".join(f"<p>{cite(t)}</p>" for t in (p.get("text") if isinstance(p.get("text"), list) else [p.get("text")]) if t) + "</section>"
                    for p in (r.get("parts") or [])[:7] if isinstance(p, dict))
    src = "".join(f'<li id="s{i + 1}"><a href="{e(p["u"])}">위키백과, {e(p["t"])}</a></li>' if p["u"].startswith("https://ko.wikipedia.org/") else f'<li id="s{i + 1}">위키백과, {e(p["t"])}</li>' for i, p in enumerate(wiki))
    src += "".join(f'<li id="s{n + i + 1}">{e(v["t"])} <span>{e(v["by"])}, 제목만 참고</span></li>' for i, v in enumerate(news))
    d = (body.folder("문서") if WIN else DATA) / "노바 글"
    d.mkdir(parents=True, exist_ok=True)
    f = plus.free(d / (plus.BADNAME.sub(" ", q).strip(" .")[:40] + " 조사.html"))
    f.write_text(f"""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>{e(q)} 조사</title><style>
:root{{--bg:#f7f3ea;--ink:#14263a;--dim:#5a6c7d;--gold:#a8660a;--line:#14263a26}}@media(prefers-color-scheme:dark){{:root{{--bg:#071524;--ink:#f6efe2;--dim:#a9c4d3;--gold:#ffc468;--line:#9adfff3a}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:18px/1.8 "Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere}}main{{max-width:44rem;margin:auto;padding:9vh 24px 12vh}}
h1{{font:700 clamp(34px,6vw,58px)/1.2 Batang,"Noto Serif KR",serif;margin:0 0 18px;text-wrap:balance}}.one{{font-size:21px;color:var(--gold);margin:0 0 6vh;padding-bottom:4vh;border-bottom:1px solid var(--line)}}
h2{{font:700 25px/1.4 Batang,"Noto Serif KR",serif;margin:5vh 0 8px}}p{{margin:0 0 14px}}a{{color:var(--gold)}}.c{{font-size:12px;vertical-align:super;text-decoration:none;padding:0 2px}}ol{{padding-left:24px;font-size:16px}}li span,footer{{color:var(--dim)}}li:target{{outline:2px solid var(--gold);outline-offset:4px}}footer{{margin-top:7vh;font-size:15px}}</style>
<main><h1>{e(q)}</h1><p class="one">{cite(r.get("one"))}</p>{parts}<section><h2>참고한 자료</h2><ol>{src}</ol></section>
<footer>{time.strftime("%Y년 %m월 %d일")}, 노바가 위키백과와 뉴스 제목을 읽고 AI로 정리했어요. 틀린 내용이 있을 수 있으니 중요한 건 원문을 확인하세요.</footer></main></html>""", "utf-8")
    return f
