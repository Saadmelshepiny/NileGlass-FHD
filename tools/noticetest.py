#!/usr/bin/env python3
"""Plugin status files, the notices list, a line that went down, the wallpaper.  argv: PYROOT"""
import importlib.util, json, os, sys, tempfile, time, types
import xml.etree.ElementTree as ET
PY = sys.argv[1]
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


def load(name, path):
	spec = importlib.util.spec_from_file_location(name, os.path.join(PY, path))
	m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m


popups = []
sys.modules["Tools"] = types.ModuleType("Tools")
sys.modules["Tools.Notifications"] = types.SimpleNamespace(AddPopup=lambda *a, **k: popups.append(a))
sys.modules["Screens"] = types.ModuleType("Screens")
sys.modules["Screens.MessageBox"] = types.SimpleNamespace(MessageBox=types.SimpleNamespace(TYPE_WARNING=2, TYPE_INFO=1))
import threading
threading.Thread.start = lambda self: self.run()          # writes at once in the test
sys.path.insert(0, PY)
import Components  # noqa
N = load("Components.NileGlassNotices", "Components/NileGlassNotices.py")
T = tempfile.mkdtemp()
N.NOTICES = os.path.join(T, "notices.json"); N.STATUS_DIR = os.path.join(T, "status"); os.makedirs(N.STATUS_DIR)
Components.NileGlassNotices = N

check("added", N.add("SaadEPG", "الدليل اتحدث", "1200 برنامج", "ok", False, "k1"))
check("the same key not twice", not N.add("SaadEPG", "الدليل اتحدث", "", "ok", False, "k1"))
N.add("الإيمو", "السطر X واقع", "", "warn", True, "k2")
check("popup only when asked", len(popups) == 1 and "السطر X واقع" in popups[0][0], popups)
check("unread count", N.unread() == 2)
check("kept on disk", len(json.load(open(N.NOTICES))) == 2)
N.markRead()
check("read", N.unread() == 0 and all(n["read"] for n in json.load(open(N.NOTICES))))

now = time.time()
json.dump({"name": "SaadEPG", "badge": "EPG 45%", "text": "تحديث الدليل 45%", "level": "busy", "updated": now, "ttl": 300,
	"notify": {"id": "a1", "title": "بدأ تحديث الدليل", "popup": False}}, open(os.path.join(N.STATUS_DIR, "SaadEPG.json"), "w"))
json.dump({"name": "Subs", "badge": "SUB خطأ", "level": "error", "updated": now}, open(os.path.join(N.STATUS_DIR, "Subs.json"), "w"))
json.dump({"name": "Old", "badge": "OLD", "level": "error", "updated": now - 3600, "ttl": 60}, open(os.path.join(N.STATUS_DIR, "Old.json"), "w"))
open(os.path.join(N.STATUS_DIR, "Bad.json"), "w").write("{not json")
st = N.statuses(now)
check("status files read, broken ones skipped, worst first", [d["name"] for d in st] == ["Old", "Subs", "SaadEPG"], [d["name"] for d in st])
check("badges: fresh only, worst first", N.badges(now, limit=3) == ["SUB خطأ", "EPG 45%"], N.badges(now, limit=3))
N.collect(now)
N.collect(now)
check("a plugin's notify goes in once", sum(1 for n in N.load() if n["title"] == "بدأ تحديث الدليل") == 1)
N.clear()
check("clear", N.load() == [] and json.load(open(N.NOTICES)) == [])

# ---- line watch: only lines that worked, after 3 minutes, once; back again
for n in ("enigma",):
	sys.modules[n] = types.SimpleNamespace(eTimer=object)
for n in ("Components.ActionMap", "Components.Label", "Components.ScrollLabel", "Components.Sources.List", "Components.Sources.StaticText", "Screens.ChoiceBox", "Screens.Screen"):
	sys.modules[n] = types.SimpleNamespace(ActionMap=object, Label=object, ScrollLabel=object, List=object, StaticText=object, ChoiceBox=object, Screen=object)
sys.modules["Components.Sources"] = types.ModuleType("Components.Sources")
pkg = types.ModuleType("ngs"); pkg.__path__ = [os.path.join(PY, "Plugins/Extensions/NileGlassSetup")]; sys.modules["ngs"] = pkg
sys.modules["ngs.readers"] = types.SimpleNamespace(NileGlassReaders=object, SECRET=(), findCCcamCfg=lambda: None, findServerFile=lambda *a: None, runningEmu=lambda: (None, None), webif=lambda *a: None)
sys.modules["Components.NileGlassCore"] = types.SimpleNamespace(confBool=lambda s, k, d=True: d)
C = load("ngs.camcenter", "Plugins/Extensions/NileGlassSetup/camcenter.py")
W = C.LineWatch()
row = lambda name, ok: (name, "سطر", "h", "1", "cccam", "", "متصل" if ok else "خطأ", C.GREEN if ok else C.RED)
popups.clear()
W.got([row("line1", True), row("card", False)])
for i in range(2):
	W.got([row("line1", False), row("card", False)])
check("no note before 3 checks", not N.load())
W.got([row("line1", False), row("card", False)])
W.got([row("line1", False), row("card", False)])
titles = [n["title"] for n in N.load()]
check("one note after 3 minutes, none for a reader that never worked", titles == ["السطر line1 واقع من 3 دقايق"] and len(popups) == 1, titles)
W.got([row("line1", True)])
check("and one when it is back", [n["title"] for n in N.load()][-1] == "السطر line1 رجع يشتغل")

# ---- wallpaper
sys.modules["enigma"] = types.SimpleNamespace(ePixmap=object, BT_SCALE=1)
sys.modules["Components.Renderer"] = types.ModuleType("Components.Renderer")
sys.modules["Components.Renderer.Renderer"] = types.SimpleNamespace(Renderer=object)
WP = load("Components.Renderer.NGWallpaper", "Components/Renderer/NGWallpaper.py")
d1, d2 = os.path.join(T, "w1"), os.path.join(T, "w2"); os.makedirs(d1); os.makedirs(d2)
for d, names in ((d1, ("mine.jpg", "b.png")), (d2, ("nile_night.jpg", "mine.jpg", "x.txt"))):
	for n in names:
		open(os.path.join(d, n), "w").write("x")
pics = WP.pictures((d1, d2))
check("wallpapers: the user's own first, no doubles, pictures only", [n for n, p in pics] == ["b.png", "mine.jpg", "nile_night.jpg"] and pics[1][1].startswith(d1), pics)
check("a chosen one", WP.chosen("nile_night.jpg", folders=(d1, d2)).endswith("w2/nile_night.jpg"))
day = [WP.chosen("daily", now=time.mktime((2026, 11, 28 + i, 12, 0, 0, 0, 0, -1)), folders=(d1, d2)) for i in range(3)]
check("daily: another one each day", len(set(day)) == 3, day)
check("none / missing", WP.chosen("", folders=(d1, d2)) is None and WP.chosen("gone.jpg", folders=(d1, d2)) is None)
S = load("Components.NileGlassStyle", "Components/NileGlassStyle.py")
root = ET.parse(os.path.join(PY, "../../../share/enigma2/NileGlass_FHD/skin.xml")).getroot()
menu = [s for s in root.findall("screen") if s.get("name") == "Menu"][0]
check("the wallpaper goes under the event picture of the menu", S._addWallpaper(menu) and [e.get("render") for e in menu.iter("widget") if e.get("render") in ("NGWallpaper", "NGPoster") and e.get("size") == "1920,1080"][:2] == ["NGWallpaper", "NGPoster"])
S._dropMenuBackdrops(menu)
check("with the event picture off the wallpaper stays", any(e.get("render") == "NGWallpaper" for e in menu.iter("widget")) and not any(e.get("render") == "NGPoster" and e.get("size") == "1920,1080" for e in menu.iter("widget")))
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
