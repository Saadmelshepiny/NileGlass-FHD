# -*- coding: utf-8 -*-
# NileGlass FHD - logos you put in your own folders (the skin ships none).
#
#   <folder>/sat/       7.0W.png  70W.png  nilesat.png      (satellite)
#   <folder>/provider/  cbc.png  osn.png  bein.png          (package / provider)
#   <folder>/crypt/     nagra.png  viaccess.png  1810.png   (encryption system or CAID)
#
# <folder> is the first one of these that exists:
#   [extras] logo_dir in nileglass.conf, /media/hdd/NileGlass/logos,
#   /media/usb/NileGlass/logos, /media/mmc/NileGlass/logos, /etc/enigma2/NileGlass_FHD/logos
# File names are matched in lower case, without spaces or signs.  When there
# is no file the text is shown as before.

import os
import re
import time

FOLDERS = ("/media/hdd/NileGlass/logos", "/media/usb/NileGlass/logos", "/media/mmc/NileGlass/logos", "/etc/enigma2/NileGlass_FHD/logos")
SUB = {"sat": ("sat", "satellite", "satlogos"), "provider": ("provider", "prov", "package"), "crypt": ("crypt", "crypto", "caid")}
ALIAS = {"nagravision": "nagra", "nds": "videoguard", "videoguard": "nds", "irdeto": "irdeto", "conax": "conax", "biss": "biss",
	"cryptoworks": "cryptoworks", "powervu": "powervu", "viaccess": "viaccess", "seca": "mediaguard", "mediaguard": "seca"}
_files = {"at": 0, "map": {}}
_found = {}


def roots():
	out = []
	try:
		from Components.NileGlassCore import confGet
		d = confGet("extras", "logo_dir", "")
		if d:
			out.append(d)
	except Exception:
		pass
	return out + list(FOLDERS)


def key(name):
	return re.sub(r"[^0-9a-z؀-ۿ.]", "", (name or "").lower()).strip(".")


def files(now=None):
	"""{kind: {key: path}} of the first logo folder there is (looked at again every 2 minutes)"""
	now = now or time.time()
	if now - _files["at"] < 120 and _files["at"]:
		return _files["map"]
	m = {k: {} for k in SUB}
	for r in roots():
		if not os.path.isdir(r):
			continue
		for kind, subs in SUB.items():
			for s in subs:
				d = os.path.join(r, s)
				if not os.path.isdir(d):
					continue
				try:
					for f in os.listdir(d):
						if f.lower().endswith((".png", ".jpg")):
							m[kind].setdefault(key(os.path.splitext(f)[0]), os.path.join(d, f))
				except OSError:
					pass
		break
	_files.update(at=now, map=m)
	_found.clear()
	return m


def candidates(kind, text):
	text = (text or "").strip()
	if not text:
		return []
	out = []
	if kind == "sat":
		m = re.search(r"(\d+(?:\.\d)?)\s*°?\s*([EW])", text, re.I)
		if m:
			num, d = m.group(1), m.group(2).upper()
			whole = num.split(".")[0]
			out += [num + d, num.replace(".", "") + d, whole + d, ("%s.0%s" % (whole, d)) if "." not in num else ""]
		out += [w for w in re.split(r"[\s,()/]+", text) if len(w) > 2 and not re.match(r"^[\d.°]+[EW]?$", w, re.I)]
	elif kind == "crypt":
		for part in re.split(r"[·,/|]+", text):
			part = part.strip()
			for w in part.split():
				if re.match(r"^(0x)?[0-9a-f]{4}$", w, re.I):
					out.append(w.lower().replace("0x", ""))
				else:
					out += [w, ALIAS.get(w.lower(), "")]
	else:
		out += [text, text.split("(")[0], re.sub(r"\(.*?\)", "", text)] + re.findall(r"\(([^)]*)\)", text)
	seen = []
	for c in out:
		k = key(c)
		if k and k not in seen:
			seen.append(k)
	return seen


def find(kind, text):
	"""-> the file of the logo, or ''"""
	m = files().get(kind) or {}
	if not m:
		return ""
	k = (kind, text)
	if k not in _found:
		_found[k] = next((m[c] for c in candidates(kind, text) if c in m), "")
	return _found[k]
