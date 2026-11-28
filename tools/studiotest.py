#!/usr/bin/env python3
"""Skin Studio + infobar elements: only [style] keys with allowed values are
written, the code is needed for every change (5 wrong -> a pause), the TMDB key
is never served; hidden infobar elements leave the infobar.  argv: PYROOT"""
import copy, importlib.util, json, os, sys, tempfile, types
import xml.etree.ElementTree as ET
PY = sys.argv[1]
fails = []


def check(name, ok, extra=""):
	print(("PASS " if ok else "FAIL ") + name, "" if ok else extra)
	if not ok:
		fails.append(name)


sys.path.insert(0, PY)
import Components  # noqa
spec = importlib.util.spec_from_file_location("Components.NileGlassStyle", os.path.join(PY, "Components/NileGlassStyle.py"))
S = importlib.util.module_from_spec(spec); sys.modules["Components.NileGlassStyle"] = S; spec.loader.exec_module(S)
T = tempfile.mkdtemp()
conf = os.path.join(T, "nileglass.conf")
open(conf, "w").write("[tmdb]\napi_key = SECRETKEY123\n\n[style]\naccent = gold\nlook = carbon\nib_hide = weather,bogus\n")
real = S.readStyle
S.readStyle = lambda confFile=conf: real(conf)
check("unknown hidden elements dropped", S.readStyle()["ib_hide"] == "weather")

pkg = types.ModuleType("ngs"); pkg.__path__ = [os.path.join(PY, "Plugins/Extensions/NileGlassSetup")]; sys.modules["ngs"] = pkg
written = {}
mod = types.ModuleType("ngs.startup"); mod.setConf = lambda v: written.update(v); sys.modules["ngs.startup"] = mod
spec = importlib.util.spec_from_file_location("ngs.studio", os.path.join(pkg.__path__[0], "studio.py"))
St = importlib.util.module_from_spec(spec); sys.modules["ngs.studio"] = St; spec.loader.exec_module(St)
St.PIN_FILE = os.path.join(T, "pin")
p = St.pin()
check("a 4-digit code, kept", len(p) == 4 and p.isdigit() and St.pin() == p)
m = St.meta()
txt = json.dumps(m, ensure_ascii=False)
check("the page data has the style, never the TMDB key", m["style"]["accent"] == "gold" and "SECRETKEY123" not in txt and "api_key" not in txt)
check("choices for every select", all(k in m["choices"] for k in ("look", "accent", "font", "ib_color", "infobar", "font_size")))
c = St.clean({"accent": "red", "look": "nope", "lite": "true", "api_key": "x", "ib_hide": "signal,evil", "font_size": "110", "transparency": "33"})
check("only known keys with allowed values", c == {"accent": "red", "lite": "1", "ib_hide": "signal", "font_size": "110"}, c)
ok, why = St.allowed("0000" if p != "0000" else "1111", now=1000)
check("wrong code refused", not ok and "الكود غلط" in why)
for i in range(5):
	St.allowed("x", now=1001)
check("after 5 wrong: a pause even with the right code", not St.allowed(p, now=1002)[0])
check("a minute later the right code works", St.allowed(p, now=1100)[0])
S.apply = lambda: None
S.USER_XML = os.path.join(T, "u.xml"); open(S.USER_XML, "w").write("<skin/>")
S._xmlProblems = lambda x: []
r = St.save({"accent": "red", "api_key": "x"})
check("save writes only [style]", r["ok"] and written == {"style": {"accent": "red"}}, (r, written))
check("nothing to save", St.save({"api_key": "x"})["ok"] is False)

# infobar elements
root = ET.parse(os.path.join(PY, "../../../share/enigma2/NileGlass_FHD/skin.xml")).getroot()
ib = [s for s in root.findall("screen") if s.get("name") == "InfoBar"][0]
n0 = len(list(ib.iter()))
for el in S.IB_ELEMENTS:
	s2 = copy.deepcopy(ib)
	check("hide %s removes something" % el, S._hideElements(s2, [el]) and len(list(s2.iter())) < n0)
s2 = copy.deepcopy(ib)
S._hideElements(s2, ["codec"])
check("hiding the codec keeps the CA caption of the encryption", any(e.get("text") == "CA" for e in s2.iter("eLabel")))
s2 = copy.deepcopy(ib)
S._hideElements(s2, ["ecm"])
check("hiding the encryption takes its CA caption", not any(e.get("text") == "CA" for e in s2.iter("eLabel")))
s2 = copy.deepcopy(ib)
S._hideElements(s2, list(S.IB_ELEMENTS))
names = [((c.get("type"), (c.text or "").strip())) for c in s2.iter("convert")]
check("everything hidden: channel, now, clock, picon stay", ("ServiceName", "Name") in names and ("EventName", "Name") in names and ("ClockToText", "Format:%H:%M") in names and any(e.get("render") == "Picon" for e in s2.iter("widget")), names)
check("the recording mark stays", any((e.get("pixmap") or "").endswith("ib_rec_on.png") for e in s2.iter("widget")))
print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
