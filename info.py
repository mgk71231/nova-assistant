# -*- coding: utf-8 -*-
"""바깥 소식: 유튜브, 날씨, 뉴스 (모두 무료, 키 없음)"""
import html as H, json, re, shutil, subprocess, time, urllib.parse
import xml.etree.ElementTree as ET
import body
from base import NOWIN, UA, Oops, fetch, josa, note


def parse_youtube(page):
    m = re.search(r"""ytInitialData(?:"\])?\s*=\s*(?={)""", page)
    out, seen = [], set()

    def add(i, title, by="", ln=""):
        if re.fullmatch(r"[\w-]{11}", i or "") and i not in seen and len(out) < 9:
            seen.add(i)
            out.append({"id": i, "title": title or "영상", "by": by, "len": ln})
    try:
        stack = [json.JSONDecoder().raw_decode(page, m.end())[0]] if m else []
    except ValueError:
        stack = []
    while stack and len(out) < 9:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(reversed(x))
        elif isinstance(x, dict):
            v, k = x.get("videoRenderer"), x.get("lockupViewModel")
            if isinstance(v, dict):
                text = lambda n: "".join(r.get("text", "") for r in (v.get(n) or {}).get("runs", []))
                add(v.get("videoId"), text("title"), text("ownerText"), (v.get("lengthText") or {}).get("simpleText", ""))
            elif isinstance(k, dict):
                if "VIDEO" in str(k.get("contentType")):
                    t = ((k.get("metadata") or {}).get("lockupMetadataViewModel") or {}).get("title") or {}
                    add(k.get("contentId"), t.get("content"))
            else:
                stack.extend(reversed(list(x.values())))
    if not out:                                        # 유튜브가 구조를 바꿨을 때
        for i in re.findall(r'"videoId":"([\w-]{11})"', page):
            add(i, "")
    return out


def get(url):
    """파이썬으로 막히면 윈도우 기본 curl로 한 번 더"""
    try:
        return fetch(url)
    except Exception as e:
        note("urllib", type(e).__name__, e, url[:60])
    if shutil.which("curl"):
        try:
            r = subprocess.run(["curl", "-sL", "--compressed", "-m", "12", "-A", UA["User-Agent"], "-H", "Accept-Language: ko-KR,ko;q=0.9", url],
                               capture_output=True, timeout=16, creationflags=NOWIN)
            return r.stdout.decode("utf-8", "replace")
        except Exception as e:
            note("curl", type(e).__name__)
    return ""


def youtube(q, only=False):
    """-> 목록. 못 만들면 진짜 유튜브 검색 화면을 열고 None"""
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q.strip())
    page = get(url)
    found = parse_youtube(page)
    if only:
        return found
    body.close_yt()                                    # 겹쳐 있던 유튜브 창 치우기
    if found:
        return found
    note("youtube no list", len(page))
    body.nova_window(url)
    return None


# ---------- 날씨 (open-meteo) ----------
CITY = {"서울": (37.567, 126.978), "부산": (35.180, 129.075), "대구": (35.871, 128.601), "인천": (37.456, 126.705), "광주": (35.160, 126.853), "대전": (36.350, 127.385),
        "울산": (35.538, 129.311), "세종": (36.480, 127.289), "수원": (37.264, 127.029), "안성": (37.008, 127.280), "평택": (36.992, 127.113), "용인": (37.241, 127.178),
        "성남": (37.420, 127.127), "고양": (37.658, 126.832), "천안": (36.815, 127.114), "청주": (36.642, 127.489), "전주": (35.824, 127.148), "춘천": (37.881, 127.730),
        "강릉": (37.752, 128.876), "포항": (36.019, 129.343), "창원": (35.228, 128.681), "진주": (35.180, 128.108), "제주": (33.500, 126.531), "여수": (34.760, 127.662),
        "목포": (34.812, 126.392), "속초": (38.207, 128.592), "경주": (35.856, 129.225), "오산": (37.150, 127.077), "이천": (37.272, 127.435), "아산": (36.790, 127.002)}
_cache = {}


def cached(key, sec, make):
    t, v = _cache.get(key, (0, None))
    if time.time() - t < sec:
        return v
    v = make()
    _cache[key] = (time.time(), v)
    return v


def place(city):
    c = re.sub(r"(특별자치도|특별자치시|특별시|광역시|시|군|도)$", "", city.strip()) or city
    if c in CITY:
        return CITY[c]
    r = json.loads(fetch("https://geocoding-api.open-meteo.com/v1/search?count=1&language=ko&name=" + urllib.parse.quote(city))).get("results")
    if not r:
        raise Oops(f"{city} 위치를 못 찾았어요")
    return r[0]["latitude"], r[0]["longitude"]


def sky(c):
    for lim, name, icon in ((0, "맑음", "sun"), (2, "구름 조금", "part"), (3, "흐림", "cloud"), (48, "안개", "fog"), (57, "이슬비", "rain"), (67, "비", "rain"),
                            (77, "눈", "snow"), (82, "소나기", "rain"), (86, "눈", "snow"), (99, "천둥번개", "storm")):
        if c <= lim:
            return name, icon
    return "흐림", "cloud"


def weather(city):
    def make():
        la, lo = place(city)
        d = json.loads(fetch(f"https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&timezone=Asia%2FSeoul&forecast_days=3"
                             "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,relative_humidity_2m"
                             "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"))
        c, y = d["current"], d["daily"]
        name, icon = sky(c["weather_code"])
        r = lambda v: round(v) if v is not None else 0
        return {"city": city, "now": r(c["temperature_2m"]), "feel": r(c["apparent_temperature"]), "sky": name, "icon": icon, "hum": r(c["relative_humidity_2m"]),
                "days": [{"sky": sky(y["weather_code"][i])[0], "hi": r(y["temperature_2m_max"][i]), "lo": r(y["temperature_2m_min"][i]),
                          "rain": r(y["precipitation_probability_max"][i])} for i in range(3)]}
    try:
        return cached("w" + city, 900, make)
    except Oops:
        raise
    except Exception as e:
        note("weather", type(e).__name__, e)
        raise Oops("날씨를 못 가져왔어요. 인터넷을 확인해 주세요")


deg = lambda n: f"영하 {-n}도" if n < 0 else f"{n}도"


def weather_text(city, day=0):
    w = weather(city)
    d = w["days"][day]
    tip = ("눈이 올 수 있어요. 미끄럼 조심하세요" if d["sky"] == "눈" else "우산 챙기세요") if d["rain"] >= 50 else "아주 추워요. 따뜻하게 입으세요" if d["lo"] <= -8 \
        else "더위 조심하세요" if d["hi"] >= 32 else "비 걱정은 없어요" if d["rain"] < 30 else "비가 올 수도 있어요"
    if day:
        return f"{'내일' if day == 1 else '모레'} {city} 날씨는 {d['sky']}, 최저 {deg(d['lo'])}, 최고 {deg(d['hi'])}예요. {tip}"
    feel = f", 체감은 {deg(w['feel'])}" if abs(w["feel"] - w["now"]) >= 3 else ""
    return f"{josa(city, '은', '는')} 지금 {w['sky']}, {deg(w['now'])}{feel}예요. 오늘 최고 {deg(d['hi'])}, 최저 {deg(d['lo'])}예요. {tip}"


# ---------- 위키백과 (무료, 무제한) ----------
def wiki(topics):
    """-> '블랙홀은 ... 이다.' 딱 맞는 문서가 없으면 None"""
    for q in topics:
        try:
            d = json.loads(fetch("https://ko.wikipedia.org/w/api.php?action=query&format=json&prop=extracts&exintro=1&explaintext=1&exlimit=5&generator=search&gsrlimit=5&gsrsearch="
                                 + urllib.parse.quote(q), headers={"User-Agent": "NovaPersonalAssistant/4 (personal desktop use)"}, timeout=4))
        except Exception as e:
            note("wiki", type(e).__name__, e)
            return None
        k = body.norm(q)
        pages = sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
        same = [p for p in pages if body.norm(re.sub(r"\s*\(.*?\)$", "", p.get("title", ""))) == k]
        for p in same:
            t = p.get("extract") or ""
            while re.search(r"\([^()]*\)", t):
                t = re.sub(r"\s*\([^()]*\)", "", t)
            t = re.sub(r"\s+", " ", t).strip()
            if len(t) < 15 or re.search(r"다음을 가리킨|동음이의|다음과 같은 뜻|가리키는 말은 다음", t[:120]):
                continue
            out = ""
            for s in re.findall(r".+?(?:다\.|[.!?])(?=\s|$)|.+$", t):
                if out and len(out) + len(s) > 190:
                    break
                out += s
                if out.count("다.") >= 2:
                    break
            return out.strip()[:320]
    return None


# ---------- 뉴스 (구글 뉴스 RSS) ----------
def news(q=""):
    def make():
        root = ET.fromstring(fetch("https://news.google.com/rss" + ("/search?q=" + urllib.parse.quote(q) + "&" if q else "?") + "hl=ko&gl=KR&ceid=KR:ko"))
        out = []
        for i in root.iter("item"):
            t = H.unescape(i.findtext("title") or "")
            t, _, by = t.rpartition(" - ") if " - " in t else (t, "", "")
            if t:
                out.append({"t": t.strip()[:120], "by": by.strip()[:30]})
            if len(out) >= 6:
                break
        return out
    try:
        r = cached("news" + q, 900, make)
    except Exception as e:
        note("news", type(e).__name__, e)
        raise Oops("뉴스를 못 가져왔어요")
    if not r:
        raise Oops(f"{q} 소식을 못 찾았어요" if q else "새 뉴스가 없어요")
    return r
