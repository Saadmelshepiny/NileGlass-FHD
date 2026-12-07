# keepsafe (settings on the hard disk, question after a new image) + tunerwho
import importlib.util, os, sys, tempfile, time, types
PY = sys.argv[1]
P = os.path.join(PY, "Plugins/Extensions/NileGlassSetup")
pkg = types.ModuleType("ngs"); pkg.__path__ = [P]; sys.modules["ngs"] = pkg
def load(n):
	sp = importlib.util.spec_from_file_location("ngs." + n, os.path.join(P, n + ".py"))
	m = importlib.util.module_from_spec(sp); sys.modules["ngs." + n] = m; sp.loader.exec_module(m); return m
fails = []
def check(name, ok, info=""):
	print(("ok  " if ok else "FAIL"), name, "" if ok else info)
	if not ok: fails.append(name)
K = load("keepsafe")
D = load("doctor")
root = tempfile.mkdtemp()
etc = os.path.join(root, "etc"); disk = os.path.join(root, "hdd", "NileGlass", "backup")
os.makedirs(etc)
conf = os.path.join(etc, "nileglass.conf"); mark = os.path.join(etc, "NG", "keepsafe.seen")
open(conf, "w").write("[style]\nsib = tech\n")
D.CONF = conf; D.SNAP_DIR = os.path.join(etc, "NG", "snapshots")
K.MARK = mark; K.CONF = conf
K.mirror.__defaults__ = (None, mark)
K.outerDirs = lambda *a, **k: [disk]
check("nothing goes to the disk before the question", D.snapshot("save") and not os.path.isdir(os.path.join(disk, "auto")))
K.setMark(mark)
p = D.snapshot("save")
check("same settings: no second copy", len(D.snapshots()) == 1, D.snapshots())
check("the copy is on the disk too", len(os.listdir(os.path.join(disk, "auto"))) == 1)
time.sleep(1.1)
open(conf, "w").write("[style]\nsib = classic\n[lcd]\nlayout = clock\n")
D.snapshot("save")
check("changed settings: a new copy in /etc and on the disk", len(D.snapshots()) == 2 and len(os.listdir(os.path.join(disk, "auto"))) == 2)
# a new image: /etc wiped, default settings
import shutil
shutil.rmtree(os.path.join(etc, "NG")); open(conf, "w").write("[style]\n")
check("new image is noticed", K.needsQuestion(mark) and K.fresh(conf, D.SNAP_DIR))
c = K.candidates([disk], conf)
check("the newest old settings are offered", c and "layout = clock" in open(c[0][0]).read(), c)
check("defaults are not copied out before the answer", K.mirror(conf, [disk], mark) == [] and len(os.listdir(os.path.join(disk, "auto"))) == 2)
old = time.time() - 10 * 86400
os.utime(conf, (old, old))
check("an old settings file is not a new image", not K.fresh(conf, D.SNAP_DIR))
open(conf, "w").write("[extras]\nlcd = 1\n")
check("front display wanted is read", K.lcdWanted(conf))
# tunerwho
sys.modules["ServiceReference"] = types.SimpleNamespace(ServiceReference=lambda r: types.SimpleNamespace(getServiceName=lambda: "SS-3 HD"))
T = load("tunerwho")
class FE:
	def __init__(s, n, pol): s.n, s.pol = n, pol
	def getFrontendData(s): return {"tuner_number": s.n}
	def getTransponderData(s, o): return {"polarization": s.pol, "frequency": 10845000, "orbital_position": 160}
class Svc:
	def __init__(s, fe): s.fe = fe
	def frontendInfo(s): return s.fe
rec = Svc(FE(1, 1))
nav = types.SimpleNamespace(getCurrentService=lambda: Svc(FE(0, 0)), getCurrentlyPlayingServiceReference=lambda: "1:0:1",
	RecordTimer=types.SimpleNamespace(timer_list=[]), pnav=types.SimpleNamespace(getRecordings=lambda s: [rec]))
h = T.holders(types.SimpleNamespace(nav=nav))
check("tuner holders: your channel and a background holder", len(h) == 2 and h[0][0] == "A" and h[0][2] == "H 10845 16.0°E" and h[1][0] == "B" and "خلفية" in h[1][1], h)
check("text says the skin holds nothing", "NileGlass نفسه مش بيمسك موالف" in T.text(types.SimpleNamespace(nav=nav)))
print("\n%d failed" % len(fails) if fails else "\nall passed")
