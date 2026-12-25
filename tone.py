# -*- coding: utf-8 -*-
"""목소리 높이 맞추기: 말마다 달라지는 높이를 기준에 맞춘다. 음색과 말하는 속도는 그대로 둔다 (PSOLA)"""
import numpy as np

BASE = {"X1": 118, "X2": 106, "X3": 122, "M1": 125, "M2": 93, "M3": 109, "M4": 118, "M5": 101}

SEEN = {}


def track(a, sr):
    """10ms마다의 높이. 목소리가 아닌 곳은 0"""
    hop, n = sr // 100, int(sr * .045)
    k = max(1, (len(a) - n) // hop)
    x = np.lib.stride_tricks.sliding_window_view(np.pad(a, (0, n + hop)), n)[::hop][:k] * np.hanning(n)
    size = 1 << int(np.ceil(np.log2(2 * n)))
    c = np.fft.irfft(np.abs(np.fft.rfft(x, size)) ** 2)
    w = np.fft.irfft(np.abs(np.fft.rfft(np.hanning(n), size)) ** 2)
    lo, hi = int(sr / 330), int(sr / 65)
    r = c[:, lo:hi] / (w[lo:hi] / w[0]) / np.maximum(c[:, :1], 1e-9)
    # 한 옥타브 낮게 잡는 실수를 막으려고, 거의 같은 세기면 높은 쪽(짧은 주기)을 고른다
    i = np.argmax(r >= r.max(1, keepdims=True) * .92, axis=1)
    i = np.array([p + int(np.argmax(q[p:p + 12])) for p, q in zip(i, r)])
    loud = np.sqrt((x ** 2).mean(1))
    f = np.where((r[np.arange(k), i] > .5) & (loud > .12 * np.percentile(loud, 95)), sr / (i + lo), 0.0)
    m = np.median(f[f > 0]) if (f > 0).any() else 0
    return np.where((f > m * .55) & (f < m * 1.9), f, 0.0), m


def shift(a, sr, ratio, f):
    """높이만 ratio배"""
    hop, n = sr // 100, len(a)
    k = np.ones(max(3, sr // 900)) / max(3, sr // 900)
    low = np.convolve(a, k, "same")                    # 주기의 꼭대기를 찾기 쉽게 부드럽게
    marks, T, t = [], [], 0
    idle = sr // 125
    while t < n:
        p = f[min(len(f) - 1, t // hop)]
        if p > 0:
            q = int(sr / p)
            old = marks and T[-1] != idle
            a0, a1 = (max(marks[-1] + 1, t - q // 5), t + q // 5 + 1) if old else (t, t + q)
            s = low[a0:min(n, a1)]
            if not len(s):
                break
            t = a0 + int(np.argmax(s))
            marks.append(t)
            T.append(q)
            t += q
        else:
            marks.append(t)
            T.append(idle)
            t += idle
    if len(marks) < 4:
        return a
    marks, T = np.array(marks), np.array(T)
    out, sumw, t = np.zeros(n + sr // 10), np.zeros(n + sr // 10), float(marks[0])
    while t < n:
        i = int(np.searchsorted(marks, t))
        i = min(len(marks) - 1, i if i == 0 or i < len(marks) and marks[i] - t < t - marks[i - 1] else i - 1)
        q, c = int(T[i]), int(marks[i])
        a0, a1 = max(0, c - q), min(n, c + q)
        w = np.hanning(2 * q + 1)[a0 - c + q:a1 - c + q]
        o = int(t) - (c - a0)
        cut = max(0, -o)
        out[o + cut:o + a1 - a0] += (a[a0:a1] * w)[cut:]
        sumw[o + cut:o + a1 - a0] += w[cut:]
        t += q / ratio if q != idle else q
    return (out / np.maximum(sumw, .35))[:n]


def even(a, sr, voice):
    """말 한 마디를 그 목소리의 기준 높이와 크기로"""
    if len(a) < sr // 5:
        return level(a)
    f, m = track(a, sr)
    want = BASE.get(voice, 0)
    if m and not want:                                 # 기준이 없는 목소리는 첫 몇 마디의 가운데 높이를 기준으로 삼는다
        h = SEEN.setdefault(voice, [])
        if len(h) < 9:
            h.append(float(m))
        want = float(np.median(h))
    if m and want and (f > 0).sum() > 8:
        d = 12 * np.log2(want / m)
        d = float(np.clip(d * .85, -5, 5))             # 말끝을 올리는 것 같은 자연스러운 차이는 조금 남긴다
        if abs(d) > .4:
            a = shift(a, sr, 2 ** (d / 12), f)
    return level(a)


def level(a):
    p = np.abs(a)
    top = float(p.max()) if len(a) else 0
    if top < .02:
        return a
    loud = p > .1 * top
    return np.clip(a * min(.13 / max(1e-4, float(np.sqrt((a[loud] ** 2).mean()))), .9 / top), -1, 1)
