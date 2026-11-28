#!/usr/bin/env python3
"""Home screen + search data: Arabic matching, resume points of recordings,
lamedb channels (your bouquets first), what you usually watch at this hour,
the cursor skips part titles.  argv: PYROOT"""
import importlib.util, os, struct, sys, tempfile, time, types
PY = sys.argv[1]
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


def load(name, path):
	spec = importlib.util.spec_from_file_location(name, os.path.join(PY, path))
	m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m


pkg = types.ModuleType("ngs"); pkg.__path__ = [os.path.join(PY, "Plugins/Extensions/NileGlassSetup")]; sys.modules["ngs"] = pkg
D = load("ngs.homedata", "Plugins/Extensions/NileGlassSetup/homedata.py")
check("arabic forms match", D.matches("الاهلي", "مباراة الأهلي والزمالك") and D.matches("قناه", "قناة") and D.matches("mbc masr", "MBC MASR HD") and not D.matches("zamalek", "Ahly"))
check("every word must be there", D.matches("ماتش الاهلي", "ماتش اليوم: الأهلي") and not D.matches("ماتش الاهلي", "الأهلي"))
check("durations", D.dur(3700) == "1 س 1 د" and D.dur(120) == "2 د" and D.dur(7200) == "2 س")

T = tempfile.mkdtemp()
mv = os.path.join(T, "movie"); os.makedirs(os.path.join(mv, "series"))
def rec(path, title, last):
	open(path, "wb").write(b"x")
	open(path + ".meta", "w").write("1:0:19:1:2:3:C00000:0:0:0:\n%s\ndesc\n" % title)
	if last is not None:
		open(path + ".cuts", "wb").write(struct.pack(">QI", 90000 * 10, 0) + struct.pack(">QI", 90000 * last, 3))
rec(os.path.join(mv, "20261120 2100 - MBC - Film One.ts"), "فيلم واحد", 2100)
time.sleep(0.02)
rec(os.path.join(mv, "series", "20261121 2000 - CBC - Episode.ts"), "مسلسل ح 3", 900)
rec(os.path.join(mv, "20261119 1800 - X - Short.ts"), "قصير", 30)
rec(os.path.join(mv, "20261118 1800 - X - New.ts"), "جديد", None)
check("last played mark from .cuts", D.lastPosition(os.path.join(mv, "20261120 2100 - MBC - Film One.ts.cuts")) == 2100)
cw = D.continueWatching([mv])
check("continue watching: stopped in the middle, last first, in a sub folder too", [c[1] for c in cw] == ["مسلسل ح 3", "فيلم واحد"], cw)
recs = D.recordings([mv])
check("recordings with titles from .meta", {r[1] for r in recs} == {"فيلم واحد", "مسلسل ح 3", "قصير", "جديد"}, recs)
check("search recordings", [r[1] for r in D.searchRecordings("فيلم", recs)] == ["فيلم واحد"])

lam = os.path.join(T, "lamedb")
open(lam, "w").write("eDVB services /4/\ntransponders\nend\nservices\n"
	"0001:00c00000:0002:0003:1:0\nAl Ahly TV\np:Nilesat,c:000001\n"
	"0004:00c00000:0002:0003:25:0\nالأهلي HD\np:Nile,c:000001\n"
	"0005:00c00000:0002:0003:1:0\nZamalek\np:Nile\nend\n")
sv = D.lamedbServices((lam,))
check("lamedb v4 read", sv[0] == ("1:0:1:1:2:3:C00000:0:0:0:", "Al Ahly TV", "Nilesat") and sv[1][0] == "1:0:19:4:2:3:C00000:0:0:0:", sv)
lam5 = os.path.join(T, "lamedb5")
open(lam5, "w").write('eDVB services /5/\ns:0001:00c00000:0002:0003:1:0,"Al Ahly TV",p:Nilesat,c:000001\ns:0004:00c00000:0002:0003:25:0,"الأهلي HD",p:Nile\n')
check("lamedb5 read", D.lamedbServices((lam5,))[1] == ("1:0:19:4:2:3:C00000:0:0:0:", "الأهلي HD", "Nile"), D.lamedbServices((lam5,)))
bq = os.path.join(T, "bq"); os.makedirs(bq)
open(os.path.join(bq, "userbouquet.fav.tv"), "w").write("#NAME Fav\n#SERVICE 1:0:19:4:2:3:C00000:0:0:0:\n")
inb = D.bouquetRefs(bq)
hits = D.searchChannels("اهلي", sv, inb) + D.searchChannels("ahly", sv, inb)
check("channel search in Arabic and English", [h[1] for h in hits] == ["الأهلي HD", "Al Ahly TV"], hits)
check("your bouquets first", D.searchChannels("ا", [("1:0:1:9:2:3:C00000:0:0:0:", "اخر", ""), ("1:0:19:4:2:3:C00000:0:0:0:", "الأهلي HD", "")], inb)[0][1] == "الأهلي HD")

# what you usually watch at this hour
W = load("Components.NileGlassWatch", "Components/NileGlassWatch.py")
W.FILE = os.path.join(T, "watch.json"); W._data = None
at = time.mktime((2026, 11, 20, 21, 10, 0, 0, 0, -1))
for i in range(40):
	W.add("1:0:19:4:2:3:C00000:0:0:0:", 60, now=at - 86400 * (i % 5))
for i in range(20):
	W.add("1:0:1:5:2:3:C00000:0:0:0:", 60, now=at - 3600 * 12)
check("usual now: the 21:00 channel", W.usualNow(now=at) == ["19:4:2:3:C00000"], W.usualNow(now=at))
check("usual at 09:00 another", W.usualNow(now=at - 3600 * 12)[:1] == ["1:5:2:3:C00000"], W.usualNow(now=at - 3600 * 12))
check("key back to a reference", W.refOf("19:4:2:3:C00000") == "1:0:19:4:2:3:C00000:0:0:0:" and W.refOf("http://x/y") is None)

# the cursor skips the part titles
for n in ("enigma",):
	m = types.ModuleType(n); m.eEPGCache = m.eServiceCenter = m.eServiceReference = object; sys.modules[n] = m
for n in ("Components", "Components.Sources", "Screens"):
	sys.modules.setdefault(n, types.ModuleType(n))
stub = lambda n, **kw: sys.modules.__setitem__(n, types.SimpleNamespace(**kw))
class L:
	def __init__(self, l=None): self.list, self.i = l or [], 0
	def setList(self, l): self.list = l
	def setIndex(self, i): self.i = i
	def getIndex(self): return self.i
	def getCurrent(self): return self.list[self.i]
class Scr(dict):
	def __init__(self, *a): pass
stub("Components.ActionMap", ActionMap=lambda *a, **k: None); stub("Components.Label", Label=L); stub("Components.Sources.List", List=L)
stub("Components.Sources.StaticText", StaticText=L); stub("Screens.ChoiceBox", ChoiceBox=0); stub("Screens.MessageBox", MessageBox=0); stub("Screens.Screen", Screen=Scr)
H = load("ngs.home", "Plugins/Extensions/NileGlassSetup/home.py")
s = H._Sections(); s["list"] = L()
s.setRows([("بحث", "", "", ("search", None)), H.header("part"), ("a", "", "", ("zap", 1)), ("b", "", "", ("zap", 2)), H.header("part 2"), ("c", "", "", ("zap", 3))])
s.move(1)
check("down skips a title", s["list"].i == 2)
s.move(1); s.move(1)
check("and the next one", s["list"].i == 5)
s.move(1)
check("round to the top", s["list"].i == 0)
s.move(-1)
check("up from the top to the last", s["list"].i == 5)
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
