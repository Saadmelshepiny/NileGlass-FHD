#!/usr/bin/env python3
"""4.2: tuners, HDMI output, signal history (dish), ECM history, IPTV address.  argv: PYROOT"""
import importlib.util, os, sys, tempfile, types
PY = sys.argv[1]
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


class Conv:
	CHANGED_POLL = 3
	def __init__(self, *a): pass
	def changed(self, what): pass
mods = {"Components": types.ModuleType("Components"), "Components.Converter": types.ModuleType("Components.Converter"),
	"Components.Converter.Converter": types.SimpleNamespace(Converter=Conv), "Components.Element": types.SimpleNamespace(cached=lambda f: f),
	"Components.Converter.NGPoll": types.SimpleNamespace(NGPoll=type("P", (), {"__init__": lambda s: None})),
	"enigma": types.SimpleNamespace(iServiceInformation=types.SimpleNamespace(sIsCrypted=1, sServiceref=2))}
sys.modules.update(mods)


def load(name):
	spec = importlib.util.spec_from_file_location("Components.Converter." + name, os.path.join(PY, "Components/Converter/%s.py" % name))
	m = importlib.util.module_from_spec(spec); sys.modules["Components.Converter." + name] = m; spec.loader.exec_module(m); return m


TU = load("NGTuners")
sl = [(0, "A", "DVB-S2"), (1, "B", "DVB-S2"), (2, "C", "DVB-S2X"), (3, "D", "DVB-C")]
this, others = TU.describe(sl, 0, 0b0011)
check("this tuner with its type", this == "A  (DVB-S2)", this)
check("busy and free ones", others == "مشغول: B   ·   فاضي: C، D", others)
check("all free", TU.describe(sl, 2, 0b100)[1] == "فاضي: A، B، D")

O = load("NGOutput")
root = tempfile.mkdtemp()
for f, v in (("video/videomode", "1080p50\n"), ("video/hdmi_colorspace", "444\n"), ("video/hdmi_colordepth", "10bit\n"), ("video/hdmi_hdrtype", "auto\n"), ("audio/ac3", "passthrough\n")):
	os.makedirs(os.path.join(root, "proc/stb", os.path.dirname(f)), exist_ok=True)
	open(os.path.join(root, "proc/stb", f), "w").write(v)
p = O.parts(root)
check("HDMI output from /proc/stb", p == {"mode": "1080p50", "color": "YCbCr 4:4:4", "depth": "10 بت", "hdr": "HDR تلقائي", "audio": "Dolby يعدّي للتلفزيون"}, p)
check("a box without these files: nothing", O.parts(os.path.join(root, "none")) == {})

SG = load("NGSignal")
SG.reset()
for i, v in enumerate((40, 50, 60, 70, 74, 72, 68, 60, 55)):
	SG.add(v, now=100 + i)
check("best reading kept", SG._store["best"] == 74 and len(SG._store["hist"]) == 9)
check("going down", SG.trend() == "بيقل", SG.trend())
SG.add(99, now=108.1)
check("several widgets at once count one reading", 99 not in SG._store["hist"])
c = SG.NGSignal("Best")
c.source = types.SimpleNamespace(snr=int(0.8 * 65535))
SG._store["last"] = 0
c.changed((2,))
check("reads the source on change", SG._store["hist"][-1] == 80 and c.getText() == "أحسن قراءة: 80 %", (list(SG._store["hist"])[-2:], c.getText()))
SG.reset()
check("reset (yellow)", SG._store["best"] == 0 and not SG._store["hist"])

E = load("NGEcm")
check("ECM time in ms from seconds or ms", E.ecmMs({"ecm time": "0.312"}) == 312 and E.ecmMs({"ecm time": "455 msec"}) == 455 and E.ecmMs({}) == 0)
st = E.ecmStats([300, 280, 900, 310])
check("ECM stats", st.startswith("متوسط 447 ms") and "أسرع 280" in st and "أبطأ 900" in st and "(آخر 4)" in st, st)
d = tempfile.mkdtemp(); E.ECM_FILE = os.path.join(d, "ecm.info")
E._hist["ms"].clear()
for i, t in enumerate(("0.300", "0.280", "0.900")):
	open(E.ECM_FILE, "w").write("caid: 0x1830\necm time: %s\n" % t)
	os.utime(E.ECM_FILE, (1000 + i, 1000 + i))
	E.readEcm()
E.readEcm()
check("each new ecm.info adds one time", list(E._hist["ms"]) == [300, 280, 900], list(E._hist["ms"]))

S = load("NGStreamInfo")
ref = "4097:0:1:0:0:0:0:0:0:0:http%3a//user:secret@iptv.example.com%3a8080/live/u/p/123.m3u8:Channel"
check("IPTV host only, never the user / password / path", S.streamHost(ref) == "iptv.example.com:8080", S.streamHost(ref))
check("IPTV kind", S.streamKind(ref) == "HTTP  ·  HLS  ·  GStreamer", S.streamKind(ref))
check("satellite channel: nothing", S.streamHost("1:0:19:EF10:421:1:C00000:0:0:0:") == "")

# ---- 4.2: the channel list tech line (encryption from lamedb + usual bitrate)
sys.modules["enigma"].eServiceCenter = None
sys.modules["enigma"].eServiceReference = type("R", (), {"isDirectory": 1, "isMarker": 2})
sys.modules["Components.Converter.NGBitrate"] = types.SimpleNamespace(
	engine=types.SimpleNamespace(memory=types.SimpleNamespace(load=lambda: {"1:0:19:EF10:421:1:C00000:0:0:0:": {"avg": 8200, "w": 1920, "h": 1080, "codec": "H.264"}})),
	rate=lambda k: ("%.1f Mb/s" % (k / 1000.0)) if k >= 1000 else "%d kb/s" % k, verdict=lambda k, w, h, f, c: ("good", 0.16),
	QUALITY={"good": "ممتاز", "ok": "كويس", "low": "ضعيف"})
TP = load("NGServiceTp")
lamedb4 = "eDVB services /4/\ntransponders\nend\nservices\nef10:00c00000:0421:0001:25:0\nMBC Masr HD\np:MBC,c:000201,C:1810,C:0500,C:1810\n0001:00c00000:0001:0001:1:0\nFree\np:FTA\nend\n"
cm = TP.parseCaids(lamedb4)
check("lamedb: encryption ids of a channel", cm.get((0xef10, 0x421, 1, 0xc00000)) == [0x1810, 0x500, 0x1810], cm)
check("lamedb: a free channel has none", (1, 1, 1, 0xc00000) not in cm)
l5 = 's:ef10:00c00000:0421:0001:25:0,"MBC Masr HD",p:MBC,C:1810,C:0500\n'
check("lamedb5 too", TP.parseCaids(l5, True).get((0xef10, 0x421, 1, 0xc00000)) == [0x1810, 0x500], TP.parseCaids(l5, True))
check("system names, no repeats", TP.systems([0x1810, 0x500, 0x1830]) == ["Nagra", "Viaccess"], TP.systems([0x1810, 0x500, 0x1830]))
u = TP.usualText(TP.usual("1:0:19:ef10:421:1:c00000:0:0:0:"))
check("usual bitrate of the channel (ref case does not matter)", u == "عادةً 8.2 Mb/s 1920x1080 H.264 (ممتاز)", u)
check("never watched: nothing", TP.usualText(TP.usual("1:0:19:1:1:1:C00000:0:0:0:")) == "")

# ---- 4.2: logos from your own folders
spec = importlib.util.spec_from_file_location("NileGlassLogos", os.path.join(PY, "Components/NileGlassLogos.py"))
LG = importlib.util.module_from_spec(spec); spec.loader.exec_module(LG)
lroot = tempfile.mkdtemp()
for sub, name in (("sat", "7.0W.png"), ("provider", "CBC.png"), ("crypt", "nagra.png"), ("crypt", "0500.png")):
	os.makedirs(os.path.join(lroot, sub), exist_ok=True)
	open(os.path.join(lroot, sub, name), "wb").write(b"x")
LG.FOLDERS = (lroot,)
check("satellite logo from the orbital text", LG.find("sat", "7.0°W  Nilesat").endswith("7.0W.png"), LG.candidates("sat", "7.0°W  Nilesat"))
check("provider logo from 'HD+ (CBC)'", LG.find("provider", "HD+ (CBC)").endswith("CBC.png"), LG.candidates("provider", "HD+ (CBC)"))
check("encryption logo: Nagravision -> nagra", LG.find("crypt", "Nagravision · Irdeto").endswith("nagra.png"))
check("encryption logo by CAID", LG.find("crypt", "0x0500  Viaccess").endswith("0500.png"))
check("no logo: empty (the text stays)", LG.find("sat", "13.0°E Hotbird") == "")
LG.FOLDERS = (os.path.join(lroot, "nothing"),); LG._files["at"] = 0
check("no folder: nothing at all", LG.find("sat", "7.0°W") == "")

# ---- 4.2: the film's title logo
CS = open(os.path.join(PY, "Components/NileGlassCore.py"), encoding="utf-8").read()
src = CS[CS.index("\tdef pickLogo"):CS.index("\tdef titleLogo")]
ns = {}
exec("class P:\n" + src, ns)
logos = [{"iso_639_1": "en", "file_path": "/en.png", "vote_average": 5}, {"iso_639_1": "en", "file_path": "/en2.svg", "vote_average": 9},
	{"iso_639_1": None, "file_path": "/none.png"}, {"iso_639_1": "fr", "file_path": "/fr.png"}]
check("title logo: English when no Arabic, PNG only", ns["P"].pickLogo(logos, "ar", "") == "/en.png", ns["P"].pickLogo(logos, "ar", ""))
check("title logo: the film's own language first after Arabic", ns["P"].pickLogo(logos, "ar", "fr") == "/fr.png")
check("title logo: Arabic first", ns["P"].pickLogo(logos + [{"iso_639_1": "ar", "file_path": "/ar.png"}], "ar", "fr") == "/ar.png")
check("title logo: none", ns["P"].pickLogo([], "ar", "") == "")
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
