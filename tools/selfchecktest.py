#!/usr/bin/env python3
"""4.0: fuses, the skin's own file check, inventory of screens without a skin,
plugin report, diagnosis text without secrets, crash right after an update,
restart loop, update channels.  argv: PYROOT [BH_PY]"""
import importlib.util, json, os, sys, tempfile, time, types
PY = os.path.abspath(sys.argv[1])
BH = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src/bh/lib/python"))
SK = os.path.abspath(os.path.join(PY, "../../../share/enigma2/NileGlass_FHD"))
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


def load(name, path):
	spec = importlib.util.spec_from_file_location(name, os.path.join(PY, path))
	m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m


T = tempfile.mkdtemp()
sys.path.insert(0, PY)
import Components  # noqa
notices = []
Components.NileGlassNotices = sys.modules["Components.NileGlassNotices"] = types.SimpleNamespace(add=lambda *a, **k: notices.append(a), load=lambda: [])
pkg = types.ModuleType("Plugins.Extensions.NileGlassSetup"); pkg.__path__ = [os.path.join(PY, "Plugins/Extensions/NileGlassSetup")]
for n in ("Plugins", "Plugins.Extensions"):
	sys.modules[n] = types.ModuleType(n); sys.modules[n].__path__ = []
sys.modules["Plugins.Extensions.NileGlassSetup"] = pkg
ver = {"v": "4.0.0"}
sys.modules["Plugins.Extensions.NileGlassSetup.updater"] = None
U = load("Plugins.Extensions.NileGlassSetup.updater", "Plugins/Extensions/NileGlassSetup/updater.py")
U.installedVersion = lambda: ver["v"]

# ---- fuses
F = load("Components.NileGlassFuse", "Components/NileGlassFuse.py")
F.FILE = os.path.join(T, "fuses.json")


class Base:
	def applySkin(self):
		if getattr(self, "boom", False):
			raise RuntimeError("layout failed")
		return "applied"


class Img(Base):
	def __init__(self):
		self.made = True


calls = []
F.hook(Img, "good", lambda s: calls.append("good"))
F.hook(Img, "bad", lambda s: 1 / 0)
a = Img()
check("the screen is made, the good extra ran", a.made and calls == ["good"])
check("an extra that fails blows its fuse only", list(F.blown()) == ["bad"] and F.ok("good"), F.blown())
check("applySkin still goes through", a.applySkin() == "applied")
b = Img()
check("the failed extra is left out from then on, the good one stays", calls == ["good", "good"] and b._ngHooks == ["good"])
b.boom = True
try:
	b.applySkin(); raised = False
except RuntimeError:
	raised = True
check("a hooked screen that does not open: its fuses blow, the error goes on", raised and not F.ok("good"), F.blown())
c = Img()
check("next time the screen is the image's own", "_ngHooks" not in c.__dict__ and calls == ["good", "good"])
check("kept on disk, told in the notices", set(json.load(open(F.FILE))["blown"]) == {"bad", "good"} and len(notices) == 2)
ver["v"] = "4.0.1"; F._state = None
check("a new skin version resets the fuses", F.ok("good") and F.ok("bad"))
ver["v"] = "4.0.0"; F._state = None

# ---- the skin's own files
S = load("Plugins.Extensions.NileGlassSetup.selfcheck", "Plugins/Extensions/NileGlassSetup/selfcheck.py")
S.DIR = T; S.INVENTORY = os.path.join(T, "inventory.json")
fd = os.path.join(T, "fonts"); os.makedirs(fd)
for n in ("NileGlass-Arabic.ttf", "NileGlass-ArabicBold.ttf", "NileGlass-Light.ttf", "NileGlass-Medium.ttf", "NileGlass-Regular.ttf", "andale.ttf"):
	open(os.path.join(fd, n), "w").write("x")          # made on the box when the style is applied / part of the image
probs = S.selftest(SK, (PY, BH), fontsDir=fd)
check("the shipped skin: every picture, converter and renderer is there", probs == [], probs[:8])
check("a font that is not there is named", any("NileGlass-Regular.ttf" in x for x in S.selftest(SK, (PY, BH), fontsDir=T)))
broken = os.path.join(T, "NileGlass_FHD"); os.makedirs(broken)
open(os.path.join(broken, "skin.xml"), "w").write('<skin><screen name="X"><ePixmap pixmap="NileGlass_FHD/icons/none.png"/><widget render="NoSuchRenderer" source="a"><convert type="NoSuchConv">x</convert></widget></screen></skin>')
p2 = S.selftest(broken, (PY, BH))
check("missing picture, converter and renderer are named", len(p2) == 3 and any("none.png" in x for x in p2) and any("NoSuchConv" in x for x in p2) and any("NoSuchRenderer" in x for x in p2), p2)
open(os.path.join(broken, "skin.xml"), "w").write("<skin><screen")
check("a broken XML is a problem, not an exception", len(S.selftest(broken, (PY, BH))) == 1)

# ---- inventory
sys.modules["skin"] = types.SimpleNamespace(domScreens={"Mine": (object(), "/usr/share/enigma2/NileGlass_FHD/"), "Default": (object(), "/usr/share/enigma2/skin_default/")})


def scr(name, skinName, module="Plugins.Extensions.Foo.plugin"):
	return type(name, (), {"__module__": module})() if not skinName else type(name, (), {"__module__": module, "skinName": skinName})()
for s_ in (scr("A", "Mine"), scr("B", ["Nope", "Mine"]), scr("C", "Default"), scr("D", ["Nope"]), scr("D", ["Nope"])):
	S.note(s_)
un = dict(S.unskinned())
check("screens without a NileGlass skin are counted, drawn ones are not", un == {"C  (Foo.plugin)": 1, "D  (Foo.plugin)": 2}, un)
S.failed(scr("E", "Mine"), RuntimeError("boom"))
check("a screen that failed to open is kept", S.failures()[0][0].startswith("E  (") and "boom" in S.failures()[0][1])

# ---- plugins
log = ("10:00:01 stall 2100 InfoBar GUI:2000 SaadEPG/engine.py:1375\n10:00:09 stall 1152 InfoBar GUI:1100 SaadEPG/plugin.py:3204<Screen.py:300\n"
	"10:01:00 stall 900 InfoBar GUI:800 C++\n10:02:00 stall 700 Menu GUI:600 NileGlassSetup/home.py:10\n10:03:00 stall 500 X - -\n")
card = S.pluginCard(log, [{"blame": "SaadPanel", "error": "TypeError: 'list' object is not callable", "where": "selfprof.py:79 wrapper"}, {"blame": "enigma2"}])
check("stalls per plugin with the worst line", card["SaadEPG"]["stalls"] == 2 and card["SaadEPG"]["ms"] == 3252 and card["SaadEPG"]["worst"] == (2100, "SaadEPG/engine.py:1375"), card.get("SaadEPG"))
check("the skin is in the report too", card["NileGlass (السكين)"]["stalls"] == 1)
check("crashes per plugin, enigma2's own left out", card["SaadPanel"]["crashes"] == 1 and "enigma2" not in card)
txt = "\n".join(S.pluginCardText(card))
check("report text names the line", "SaadEPG/engine.py:1375" in txt and "selfprof.py:79" in txt)

# ---- secrets
t = S.scrub("[tmdb]\napi_key = abc123\n[x]\npassword=secret\n pin = 9999\naccent = gold\nkeyword = ok\n")
check("secrets taken out, the rest kept", "abc123" not in t and "secret" not in t and "9999" not in t and "accent = gold" in t and "keyword = ok" in t, t)

# ---- crash right after an update, restart loop
G = load("Plugins.Extensions.NileGlassSetup.crashguard", "Plugins/Extensions/NileGlassSetup/crashguard.py")
st = os.path.join(T, "starts.json")
since, n = G.noteStart("4.0.0", now=1000, path=st)
check("first start of a version is remembered", since == 0 and n == 1 and G.versionFirstSeen(st) == 1000)
check("one skin crash 5 minutes after the update: offer now", G.offerNow([1], {"blame": "NileGlass", "time": 1300}, 1000))
check("one skin crash a day later: not yet", not G.offerNow([1], {"blame": "NileGlass", "time": 90000}, 1000))
check("a plugin's crash soon after: no offer", not G.offerNow([], {"blame": "Foo", "time": 1100}, 1000))
check("two skin crashes: offer", G.offerNow([1, 2], {"blame": "NileGlass", "time": 90000}, 1000))
G.noteStart("4.0.0", now=1100, path=st)
since, n = G.noteStart("4.0.0", now=1200, path=st)
check("3 starts in 5 minutes counted", n == 3 and since == 200)
since, n = G.noteStart("4.0.0", now=5000, path=st)
check("old starts fall out of the window", n == 1)
since, n = G.noteStart("4.0.1", now=5100, path=st)
check("a new version starts fresh", since == 0 and n == 1)
G.STARTS = st
flags = {"auto_safe": False, "lite": False}
sys.modules["Components.NileGlassCore"] = types.SimpleNamespace(confBool=lambda s, k, d=True: flags.get(k, d), confGet=lambda s, k, d="": flags.get(k, d))
fixed = []
sys.modules["Plugins.Extensions.NileGlassSetup.doctor"] = types.SimpleNamespace(fix=lambda fid, setConf=None: fixed.append(fid))
sys.modules["Plugins.Extensions.NileGlassSetup.startup"] = types.SimpleNamespace(setConf=lambda v: None)
G.installedVersion = lambda: "4.0.1"
notices.clear()
G.noteStart("4.0.1", now=5150, path=st)
r = G.loopGuard(None, "4.0.1", now=5200)
check("restart loop, automatic safe mode off: a notice only", r == "notice" and not fixed and len(notices) == 1, (r, fixed))
flags["auto_safe"] = True
r = G.loopGuard(None, "4.0.1", now=5250)
check("restart loop, switched on by the user: safe mode", r == "safe" and fixed == ["safemode"], (r, fixed))
flags["lite"] = True; fixed.clear()
r = G.loopGuard(None, "4.0.1", now=5300)
check("already in lite mode: not applied again", r == "notice" and not fixed)

# ---- update channels
info = {"version": "4.0.0", "ipk": "https://x/s.ipk", "sha256": "aa", "notes_ar": "ثابتة", "beta": {"version": "4.1.0", "ipk": "https://x/b.ipk", "sha256": "bb", "notes_ar": "جديد"}}
check("stable channel ignores the beta", U.pick(info, "stable")["version"] == "4.0.0")
pb = U.pick(info, "beta")
check("beta channel takes the newer beta, going back leads to stable", pb["version"] == "4.1.0" and pb["ipk"].endswith("b.ipk") and pb["sha256"] == "bb" and pb["previous"]["version"] == "4.0.0" and pb["notes_ar"].startswith("(تجريبية)"), pb)
info["beta"]["version"] = "3.9.0"
check("a beta older than stable is not taken", U.pick(info, "beta")["version"] == "4.0.0")
del info["beta"]
check("no beta block: stable", U.pick(info, "beta")["version"] == "4.0.0")
flags["channel"] = "beta"
check("channel from the settings", U.channel() == "beta")
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
