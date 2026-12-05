# -*- coding: utf-8 -*-
# NileGlass FHD - the skin checks itself, on the box.
#
#   inventory   which screens were opened without a NileGlass skin (the image's
#               or a plugin's own look), and which screens failed to open
#   selftest    the skin's files: the XML reads, every picture, font, converter
#               and renderer it names is there (a thread, files only)
#   testScreens opens and closes the skin's own screens one after the other
#               (only when you ask, from Tools)
#   pluginCard  per plugin: how often it held the GUI and where, its crashes
#   diag        everything in one text file (secrets taken out) to send
# Nothing here changes a setting.

import json
import os
import re
import threading
import time

DIR = "/etc/enigma2/NileGlass_FHD"
INVENTORY = os.path.join(DIR, "inventory.json")
SKIN_DIR = "/usr/share/enigma2/NileGlass_FHD"
PY = "/usr/lib/enigma2/python"

_inv = None
_dirty = False


# ---------------------------------------------------------------- inventory
def _load():
	global _inv
	if _inv is None:
		try:
			with open(INVENTORY, encoding="utf-8") as f:
				_inv = json.load(f)
		except Exception:
			_inv = {}
		_inv.setdefault("unskinned", {})
		_inv.setdefault("failed", {})
	return _inv


def note(screen):
	"""called for every screen that was laid out: count the ones the skin does not draw"""
	global _dirty
	try:
		import skin
		names = screen.skinName if isinstance(screen.skinName, list) else [screen.skinName]
		for n in names:
			el, path = skin.domScreens.get(n, (None, None))
			if el is not None:
				if "NileGlass" in (path or ""):
					return
				break
		cls = screen.__class__
		key = "%s  (%s)" % (cls.__name__, cls.__module__.replace("Plugins.Extensions.", "").replace("Plugins.SystemPlugins.", ""))
		d = _load()["unskinned"]
		d[key] = d.get(key, 0) + 1
		_dirty = True
	except Exception:
		pass


def failed(screen, err):
	global _dirty
	try:
		cls = screen.__class__
		d = _load()["failed"]
		d["%s  (%s)" % (cls.__name__, cls.__module__)] = "%s  ·  %s" % (time.strftime("%d/%m %H:%M"), str(err)[:160])
		for k in list(d)[:-20]:
			del d[k]
		_dirty = True
		flush()
	except Exception:
		pass


def flush():
	"""write the counts when they changed (a thread; called now and then)"""
	global _dirty
	if not _dirty or _inv is None:
		return
	_dirty = False
	un = _inv["unskinned"]
	if len(un) > 150:
		for k, _v in sorted(un.items(), key=lambda kv: kv[1])[:len(un) - 150]:
			del un[k]
	data = json.dumps(_inv, ensure_ascii=False)

	def write():
		try:
			os.makedirs(DIR, exist_ok=True)
			tmp = INVENTORY + ".tmp"
			with open(tmp, "w", encoding="utf-8") as f:
				f.write(data)
			os.replace(tmp, INVENTORY)
		except Exception as err:
			print("[NileGlass] inventory:", err)
	threading.Thread(target=write, name="NileGlass-inventory", daemon=True).start()


def unskinned(limit=40):
	return sorted(_load()["unskinned"].items(), key=lambda kv: -kv[1])[:limit]


def failures():
	return list(_load()["failed"].items())


def startFlushing():
	try:
		from enigma import eTimer
		t = eTimer()
		t.callback.append(flush)
		t.start(600000, False)
		startFlushing._t = t
	except Exception:
		pass


# ---------------------------------------------------------------- the skin's files
def selftest(skinDir=SKIN_DIR, pyRoot=PY, userXml=None, fontsDir="/usr/share/fonts"):
	"""-> list of problems (empty = fine).  Files only: safe in a thread."""
	import xml.etree.ElementTree as ET
	problems = []
	files = [os.path.join(skinDir, "skin.xml")]
	if userXml and os.path.isfile(userXml):
		files.append(userXml)
	convs, rends, pixmaps, fonts = set(), set(), set(), set()
	for f in files:
		try:
			root = ET.parse(f).getroot()
		except Exception as err:
			problems.append("%s: %s" % (os.path.basename(f), str(err)[:100]))
			continue
		for el in root.iter():
			if el.tag == "convert" and el.get("type"):
				convs.add(el.get("type"))
			if el.tag == "widget" and el.get("render"):
				rends.add(el.get("render"))
			for attr in ("pixmap", "backgroundPixmap", "selectionPixmap", "sliderPixmap", "scrollbarSliderPicture", "scrollbarBackgroundPicture"):
				v = el.get(attr)
				if v and "NileGlass_FHD/" in v:
					pixmaps.add(v)
			if el.tag == "font" and el.get("filename"):
				fonts.add(el.get("filename"))
	base = os.path.dirname(skinDir.rstrip("/"))
	for p in sorted(pixmaps):
		full = p if p.startswith("/") else os.path.join(base, p)
		if not os.path.isfile(full):
			problems.append("صورة ناقصة: %s" % p)
	roots = [pyRoot] if isinstance(pyRoot, str) else list(pyRoot)
	for kind, names in (("Converter", convs), ("Renderer", rends)):
		for n in sorted(names):
			if not any(os.path.isfile(os.path.join(r, "Components", kind, n + ext)) for r in roots for ext in (".py", ".pyc", ".pyo", ".so")):
				problems.append("%s ناقص: %s" % ("محوّل" if kind == "Converter" else "عارض", n))
	for fn in sorted(fonts):
		if not any(os.path.isfile(p) for p in (fn, os.path.join(fontsDir, fn), os.path.join(skinDir, fn), os.path.join(skinDir, "fonts", fn), os.path.join(base, fn))):
			problems.append("خط ناقص: %s" % fn)
	return problems[:60]


# ---------------------------------------------------------------- open every own screen (asked for)
def ownScreens():
	"""[(label, callable(session) -> opened screen)]"""
	def mk(mod, cls, *args):
		def go(session):
			m = __import__("Plugins.Extensions.NileGlassSetup." + mod, fromlist=[cls])
			return session.open(getattr(m, cls), *args)
		return go
	plan = [("مركز الإيمو", mk("camcenter", "NileGlassCamCenter")), ("شريط الإيمو", mk("cambar", "NileGlassCamBar")), ("معدل البت", mk("cambar", "NileGlassBitrate")),
		("الرئيسية", mk("home", "NileGlassHome")), ("الإشعارات", mk("home", "NileGlassNotices")), ("نتايج البحث", mk("home", "NileGlassSearch", "test")),
		("معلومات القناة", mk("channelinfo", "NileGlassChannelInfo")), ("الليلة", mk("tonight", "NileGlassTonight")), ("الطقس", mk("weatherscreen", "NileGlassWeather")), ("البرامج القادمة", mk("upcoming", "NileGlassUpcoming")),
		("شاشة النص", mk("textlines", "NileGlassLines", "اختبار", "اختبار"))]
	return plan


def testScreens(session, done, hold=500):
	"""opens each, closes it after `hold` ms, then done([(label, error or '')])"""
	from enigma import eTimer
	plan = ownScreens()
	results = []
	state = {"i": 0, "scr": None}
	t = eTimer()

	def step():
		t.stop()
		scr = state["scr"]
		if scr is not None:
			state["scr"] = None
			try:
				if getattr(scr, "session", None) is not None:
					scr.close()
			except Exception as err:
				results[-1] = (results[-1][0], "قفل: %s" % str(err)[:120])
			t.start(250, True)
			return
		if state["i"] >= len(plan):
			testScreens._t = None
			done(results)
			return
		label, go = plan[state["i"]]
		state["i"] += 1
		try:
			state["scr"] = go(session)
			results.append((label, ""))
		except Exception as err:
			results.append((label, str(err)[:160]))
		t.start(hold, True)
	t.callback.append(step)
	testScreens._t = t
	t.start(100, True)


# ---------------------------------------------------------------- plugins: who holds the GUI
def pluginCard(text=None, crashes=None):
	"""-> {plugin: {"stalls": n, "ms": total, "worst": (ms, where), "crashes": n, "error": last}}"""
	if text is None:
		try:
			from .perfwatch import LOG
			text = ""
			for p in (LOG + ".old", LOG):
				if os.path.isfile(p):
					with open(p, encoding="utf-8", errors="ignore") as f:
						text += f.read()
		except Exception:
			text = ""
	card = {}
	for line in text.splitlines():
		p = line.split()
		if len(p) > 5 and p[1] == "stall" and "/" in p[5]:
			where = p[5].split("<")[0]
			name = where.split("/")[0]
			if name.startswith("NileGlass"):
				name = "NileGlass (السكين)"
			try:
				ms = int(p[2])
			except ValueError:
				continue
			c = card.setdefault(name, {"stalls": 0, "ms": 0, "worst": (0, ""), "crashes": 0, "error": ""})
			c["stalls"] += 1
			c["ms"] += ms
			if ms > c["worst"][0]:
				c["worst"] = (ms, where)
	if crashes is None:
		try:
			from .crashguard import load
			crashes = load()["list"]
		except Exception:
			crashes = []
	for cr in crashes:
		b = cr.get("blame")
		if not b or b in ("enigma2", "enigma2 (C++)", "?"):
			continue
		name = "NileGlass (السكين)" if b == "NileGlass" else b
		c = card.setdefault(name, {"stalls": 0, "ms": 0, "worst": (0, ""), "crashes": 0, "error": ""})
		c["crashes"] += 1
		c["error"] = "%s  %s" % (cr.get("error", ""), cr.get("where", ""))
	return card


def pluginCardText(card=None):
	card = pluginCard() if card is None else card
	if not card:
		return ["مفيش إضافة وقّفت الواجهة أو وقّعتها في السجل الحالي."]
	out = []
	for name, c in sorted(card.items(), key=lambda kv: -(kv[1]["ms"] + kv[1]["crashes"] * 5000)):
		out.append("%s" % name)
		if c["stalls"]:
			out.append("   وقّفت الواجهة %d مرة  ·  المجموع %d ms  ·  الأسوأ %d ms عند %s" % (c["stalls"], c["ms"], c["worst"][0], c["worst"][1]))
		if c["crashes"]:
			out.append("   وقّعت الواجهة %d مرة  ·  %s" % (c["crashes"], c["error"].strip()))
		out.append("")
	out.append("للمبرمج: الشغل التقيل (قراءة ملفات كبيرة، شبكة، بناء قوايم طويلة) يتنقل لخيط في الخلفية، والنتيجة ترجع للواجهة بـ reactor.callFromThread.")
	return out


# ---------------------------------------------------------------- one file to send
_SECRET = re.compile(r"(?im)^(\s*(?:api_?key|key|password|pass|pwd|token|pin|user|httpuser|httppwd)\s*=\s*)(.+)$")


def scrub(text):
	return _SECRET.sub(lambda m: m.group(1) + "****", text or "")


def diag():
	"""the whole picture as text: versions, checks, speed, crashes, plugins, inventory, settings (no secrets)"""
	out = []
	add = lambda title: out.extend(["", "=" * 12 + " " + title + " " + "=" * 12])
	try:
		from .updater import installedVersion
		ver = installedVersion()
	except Exception:
		ver = "?"
	out.append("NileGlass FHD %s   ·   %s" % (ver, time.strftime("%Y-%m-%d %H:%M")))
	for p in ("/etc/issue", "/etc/image-version", "/proc/stb/info/model", "/proc/version"):
		try:
			with open(p, errors="ignore") as f:
				out.append("%s: %s" % (p, " | ".join(l.strip() for l in f.read(400).splitlines() if l.strip())[:200]))
		except Exception:
			pass
	try:
		import sys
		out.append("python %s" % sys.version.split()[0])
	except Exception:
		pass
	add("doctor")
	try:
		from . import doctor
		for st, title, detail, fid in doctor.checks():
			out.append("[%s] %s%s" % (st, title, ("  -  " + detail) if detail else ""))
	except Exception as err:
		out.append("doctor: %s" % err)
	add("self test")
	try:
		from Components import NileGlassStyle as S
		probs = selftest(userXml=getattr(S, "USER_XML", None))
		out.extend(probs or ["ok"])
	except Exception as err:
		out.append("selftest: %s" % err)
	add("fuses")
	try:
		from Components import NileGlassFuse as F
		b = F.blown()
		out.extend(["%s: %s" % kv for kv in b.items()] or ["none blown"])
	except Exception as err:
		out.append(str(err))
	add("screens that failed to open")
	out.extend(["%s  ->  %s" % kv for kv in failures()] or ["none"])
	add("plugins")
	out.extend(pluginCardText())
	add("speed report")
	try:
		from .perfwatch import report
		out.append(report())
	except Exception as err:
		out.append(str(err))
	add("crashes")
	try:
		from .crashguard import text
		out.extend(text(None, 20))
	except Exception as err:
		out.append(str(err))
	add("screens without a NileGlass skin (times opened)")
	out.extend(["%5d  %s" % (n, k) for k, n in unskinned(60)] or ["none recorded yet"])
	add("notices")
	try:
		from Components import NileGlassNotices as N
		out.extend(["%s  %s  %s  %s" % (time.strftime("%d/%m %H:%M", time.localtime(n.get("time", 0))), n.get("source"), n.get("title"), n.get("body")) for n in N.load()[-25:]] or ["none"])
	except Exception as err:
		out.append(str(err))
	add("settings (secrets removed)")
	try:
		with open("/etc/enigma2/nileglass.conf", encoding="utf-8", errors="ignore") as f:
			out.append(scrub(f.read()))
	except Exception as err:
		out.append(str(err))
	return scrub("\n".join(out))


def saveDiag(text=None):
	"""-> path of the written file"""
	text = diag() if text is None else text
	name = "nileglass_diag_%s.txt" % time.strftime("%Y%m%d_%H%M%S")
	for d in ("/media/hdd/NileGlass", "/media/usb/NileGlass", "/tmp/NileGlass"):
		try:
			if d.startswith("/media/") and not os.path.ismount(os.path.dirname(d)):
				continue
			os.makedirs(d, exist_ok=True)
			path = os.path.join(d, name)
			with open(path, "w", encoding="utf-8") as f:
				f.write(text)
			return path
		except Exception:
			continue
	return None
