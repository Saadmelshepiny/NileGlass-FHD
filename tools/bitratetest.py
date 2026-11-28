#!/usr/bin/env python3
"""Bitrate: Mb/s, quality by bits per point, channel memory (usual, best copy,
ranking), the 'no picture' note, the last-minute graph.  argv: PYROOT"""
import importlib.util, json, os, sys, tempfile, types
PY = sys.argv[1]
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


def mod(n, **kw):
	m = types.ModuleType(n); m.__dict__.update(kw); sys.modules[n] = m; return m


class Timer:
	def __init__(self): self.callback = []; self.active = False; self.ms = None
	def start(self, ms, single=False): self.active = True; self.ms = ms
	def stop(self): self.active = False
	def isActive(self): return self.active


ISI = types.SimpleNamespace(sVideoBitrate=101, sAudioBitrate=102, sServiceref=103, sVideoWidth=1, sVideoHeight=2, sFrameRate=3, sVideoType=4)


class Rect:
	def __init__(self, *a): self.a = a


class Canvas:
	def __init__(self): self.ops = []
	def fillRect(self, r, c): self.ops.append((r.a, c.v))
	def setSize(self, s): pass


class RGB:
	def __init__(self, v): self.v = v


mod("enigma", eTimer=Timer, iServiceInformation=ISI, eCanvas=Canvas, eRect=Rect, eSize=lambda *a: a, gRGB=RGB)


class Info:
	def __init__(self): self.v = {101: 6000, 102: 192, 1: 1920, 2: 1080, 3: 25000, 4: 1}; self.sref = "1:0:19:1:2:3:13E0000:0:0:0:"; self.name = "Sport 1 HD"
	def getInfo(self, k): return self.v.get(k, -1)
	def getInfoString(self, k): return self.sref
	def getName(self): return self.name


INFO = Info()


class TS:
	def isTimeshiftActive(self): return False


class Service:
	def info(self): return INFO
	def timeshift(self): return TS()


mod("NavigationInstance", instance=types.SimpleNamespace(getCurrentService=lambda: Service()))
mod("Components"); mod("Components.Converter"); mod("Components.Renderer")


class Converter:
	CHANGED_POLL, CHANGED_CLEAR, CHANGED_DEFAULT = 3, 1, 2
	def __init__(self, arg): self.suspended = False
	def changed(self, what): pass
	def destroy(self): pass


class Renderer:
	CHANGED_DEFAULT = 2
	def __init__(self): self.skinAttributes = []; self.instance = None; self.source = None
	def applySkin(self, d, p): return True


mod("Components.Converter.Converter", Converter=Converter)
mod("Components.Renderer.Renderer", Renderer=Renderer)
mod("Components.Element", cached=lambda f: f)
popups = []
mod("Tools"); mod("Tools.Notifications", AddPopup=lambda *a, **k: popups.append(a))
mod("Screens"); mod("Screens.MessageBox", MessageBox=types.SimpleNamespace(TYPE_WARNING=2)); mod("Screens.Standby", inStandby=None)
mod("Components.NileGlassCore", confBool=lambda s, k, d=True: d)


def load(name, path):
	spec = importlib.util.spec_from_file_location(name, os.path.join(PY, path))
	m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m


B = load("Components.Converter.NGBitrate", "Components/Converter/NGBitrate.py")
G = load("Components.Renderer.NGBitrateGraph", "Components/Renderer/NGBitrateGraph.py")
T = tempfile.mkdtemp()
B.engine.memory = B.Memory(os.path.join(T, "bitrate.json"))
B.Memory.save = lambda self: json.dump(self.data, open(self.path, "w"), ensure_ascii=False)   # no thread in the test

# ---- verdict by bits per point
check("H.264 1080i25 at 9 Mb/s: good", B.verdict(9000, 1920, 1080, 25, "H.264")[0] == "good")
check("H.264 1080i25 at 5.6 Mb/s: ok", B.verdict(5600, 1920, 1080, 25, "H.264")[0] == "ok", B.verdict(5600, 1920, 1080, 25, "H.264"))
check("H.264 1080i25 at 3 Mb/s: low", B.verdict(3000, 1920, 1080, 25, "H.264")[0] == "low")
check("HEVC needs less: 5 Mb/s good", B.verdict(5000, 1920, 1080, 25, "H.265")[0] == "good")
check("MPEG-2 needs more: 5 Mb/s SD 720x576 ok", B.verdict(5000, 720, 576, 25, "MPEG-2")[0] in ("good", "ok"))
check("no size -> no verdict", B.verdict(5000, 0, 0, 25, "H.264")[0] is None)
check("rates", B.rate(5634) == "5.6 Mb/s" and B.rate(190) == "190 kb/s" and B.mb(11532) == "11.5")
check("orbital", B.orbital("1:0:19:1:2:3:13E0000:0:0:0:") == "31.8E" and B.orbital("1:0:19:1:2:3:EEEE0000:0:0:0:") == "" and B.orbital("1:0:1:1:2:3:E080000:0:0:0:") == "0.8W")

# ---- engine
e = B.engine
conv = {k: B.NGBitrate(k) for k in ("Badge.good", "Badge.ok", "Badge.low", "Badge.none", "Quality", "Format", "Usual", "Best", "video.cur", "audio.cur", "Compact", "VideoStats")}
for c in conv.values():
	c.changed((2,))
check("fast while shown", e.timer.ms == 1000)
for i in range(40):
	INFO.v[101] = 6000 + (i % 3) * 100
	e.poll()
t = {k: c.getText() for k, c in conv.items()}
check("video in Mb/s", t["video.cur"] == "6.1" and t["audio.cur"] == "192", t)
check("badge: only the matching class shows", t["Badge.ok"].startswith("6.1 Mb/s · كويس") and t["Badge.good"] == "" and t["Badge.low"] == "" and t["Badge.none"] == "", t)
check("format line", t["Format"].startswith("1920x1080  ·  25 fps  ·  H.264  ·  0.1"), t["Format"])
check("first time on this channel", t["Usual"] == "أول مرة نقيس القناة دي", t["Usual"])
check("graph has the last seconds", len(conv["Format"].history) == 40)
# zap away -> remembered
INFO.sref, INFO.name = "1:0:19:2:2:3:C00000:0:0:0:", "Sport 1"
INFO.v[101] = 11000
e.poll()
mem = json.load(open(os.path.join(T, "bitrate.json")))
check("leaving keeps the channel's average", mem["1:0:19:1:2:3:13E0000:0:0:0:"]["avg"] in range(6000, 6201) and mem["1:0:19:1:2:3:13E0000:0:0:0:"]["name"] == "Sport 1 HD", mem)
for i in range(40):
	e.poll()
INFO.sref, INFO.name = "1:0:19:1:2:3:13E0000:0:0:0:", "Sport 1 HD"
INFO.v[101] = 3000
for i in range(20):
	e.poll()
t = {k: c.getText() for k, c in conv.items()}
check("lower than usual", t["Usual"].startswith("أقل من المعتاد بـ 5"), t["Usual"])
check("a better copy of the same channel elsewhere", t["Best"] == "نسخة أعلى جودة: 11.0 Mb/s على 19.2E", t["Best"])
r = e.memory.ranking()
check("ranking best first", r[0][2] == "Sport 1" and r[0][0] == 11000 and r[1][2] == "Sport 1 HD", r)
check("low badge now", conv["Badge.low"].getText().startswith("3.0 Mb/s · ضعيف"))

# ---- the 'no picture' note: once, live only
popups.clear()
import time as _t
e.lastVideo = _t.monotonic() - 9
INFO.v[101] = 0
e.poll()
check("note after 8 s without video", len(popups) == 1 and "مفيش بيانات صورة" in popups[0][0], popups)
e.poll()
check("only once per channel", len(popups) == 1)
e.warned = False; e.lastVideo = _t.monotonic() - 9
e.sref = INFO.sref = "1:0:1:0:0:0:0:0:0:0:/media/hdd/movie/x.ts"
e.poll(); e.lastVideo = _t.monotonic() - 9; e.stats[0].count = 20; e.poll()
check("no note for recordings", len(popups) == 1, popups)
check("recordings are not remembered", B.isFile(INFO.sref))

# ---- background pace
for c in conv.values():
	c.doSuspend(True)
e.background = True; e.kick()
check("slow in the background", e.timer.ms == 3000 and e.timer.active)
e.background = False; e.kick()
check("stopped when nothing needs it", not e.timer.active)

# ---- graph
g = G.NGBitrateGraph()
g.skinAttributes = [("size", "600,100"), ("barColor", "#112233"), ("dropColor", "#445566"), ("emptyColor", "#ff0000"), ("backColor", "#000000"), ("lineColor", "#888888")]
g.applySkin(None, None)
g.instance = Canvas()
g.source = types.SimpleNamespace(history=[5000] * 30 + [1000, 0] + [5000] * 10, usualAvg=6000)
g.draw()
cols = [c for _r, c in g.instance.ops]
check("graph: back, bars, a drop, a gap, the usual line", cols[0] == 0 and cols.count(0x112233) == 40 and 0x445566 in cols and 0xff0000 in cols and cols[-1] == 0x888888, cols[:5])
n = len(g.instance.ops); g.draw()
check("graph: no redraw without a new second", len(g.instance.ops) == n)
check("custom attributes not passed to enigma", all(a[0] == "size" for a in g.skinAttributes), g.skinAttributes)
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
