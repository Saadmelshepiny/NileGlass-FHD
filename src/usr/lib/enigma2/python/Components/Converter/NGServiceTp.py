# -*- coding: utf-8 -*-
# NileGlass FHD - where a channel is sent, for the channel under the cursor
# (it does not have to be playing), read from the channel list itself.
#
#   <convert type="NGServiceTp">Line</convert>    ->  "11938 H 27500 5/6 · DVB-S2 8PSK · 13.0°E Hotbird"
#   <convert type="NGServiceTp">Details</convert> ->  "Provider · HD · SID 1005 · TS 20700 · ON 366"
#   Tuning / Orbital / Provider / Type / Ids : the single parts
#   <convert type="NGServiceTp">Tech</convert>    ->  "Nagra · Viaccess  ·  عادةً 8.2 Mb/s 1920x1080 H.264 (ممتاز)"
#   Crypt : the encryption systems (from the channel list / lamedb)
#   Usual : the bitrate this channel usually had when you watched it (NGBitrate memory)
# IPTV channels: the stream's address instead of the transponder.

from enigma import eServiceCenter, eServiceReference, iServiceInformation

from Components.Converter.Converter import Converter
from Components.Element import cached

POL = {0: "H", 1: "V", 2: "L", 3: "R"}
FEC = {0: "Auto", 1: "1/2", 2: "2/3", 3: "3/4", 4: "5/6", 5: "7/8", 6: "8/9", 7: "3/5", 8: "4/5", 9: "9/10", 10: "6/7"}
MOD = {1: "QPSK", 2: "8PSK", 3: "QAM16", 4: "16APSK", 5: "32APSK"}
TYPES = {1: "SD", 2: "Radio", 10: "Radio", 0x11: "HD", 0x16: "SD", 0x19: "HD", 0x1F: "UHD", 0x20: "UHD", 0x86: "HD"}
SEP = "  ·  "
LAMEDB = ("/etc/enigma2/lamedb", "/etc/enigma2/lamedb5")
_caids = {"mtime": None, "map": {}}


def _key(sid, tsid, onid, ns):
	return (sid, tsid, onid, ns & 0xFFFF0000 if ns >> 16 not in (0xEEEE, 0xFFFF) else ns)


def parseCaids(text, five=False):
	"""lamedb text -> {(sid, tsid, onid, ns): [caid, ...]} (the C: entries)"""
	out = {}
	if five:
		import re
		for m in re.finditer(r'^s:([0-9a-f]+):([0-9a-f]+):([0-9a-f]+):([0-9a-f]+):\d+[^,]*,"[^"]*"(.*)$', text, re.M | re.I):
			sid, ns, tsid, onid, rest = m.groups()
			ids = [int(x[2:6], 16) for x in rest.split(",") if x.startswith("C:") and len(x) >= 6]
			if ids:
				out[_key(int(sid, 16), int(tsid, 16), int(onid, 16), int(ns, 16))] = ids
		return out
	sec = text.split("\nservices\n", 1)
	if len(sec) < 2:
		return out
	lines = sec[1].split("\n")
	i = 0
	while i + 2 < len(lines) and lines[i] != "end":
		p1 = lines[i].split(":")
		if len(p1) >= 4:
			try:
				ids = [int(x[2:6], 16) for x in lines[i + 2].split(",") if x.startswith("C:") and len(x) >= 6]
				if ids:
					out[_key(int(p1[0], 16), int(p1[2], 16), int(p1[3], 16), int(p1[1], 16))] = ids
			except ValueError:
				pass
		i += 3
	return out


def _readLamedb(p, mt):
	try:
		with open(p, encoding="utf-8", errors="ignore") as f:
			_caids["map"] = parseCaids(f.read(), p.endswith("5"))
	except Exception:
		_caids["map"] = {}
	_caids["mtime"] = (p, mt)
	_caids["busy"] = False


def lamedbCaids(paths=LAMEDB, wait=False):
	"""read in the background (a big lamedb takes seconds): empty until it is read"""
	import os
	for p in paths:
		try:
			mt = os.stat(p).st_mtime
		except OSError:
			continue
		if _caids["mtime"] != (p, mt) and not _caids.get("busy"):
			_caids["busy"] = True
			if wait:
				_readLamedb(p, mt)
			else:
				import threading
				threading.Thread(target=_readLamedb, args=(p, mt), name="NileGlass-lamedb", daemon=True).start()
		return _caids["map"]
	return {}


def systems(caids):
	try:
		from Components.Converter.NGEcm import systemName
	except Exception:
		return []
	out = []
	for c in caids or []:
		n = systemName(c) or ("%04X" % c)
		if n not in out:
			out.append(n)
	return out


def usual(sref):
	"""what NGBitrate remembers about this channel, or None"""
	try:
		from Components.Converter.NGBitrate import engine
		mem = engine.memory.load()
	except Exception:
		return None
	e = mem.get(sref)
	if e is None:
		head = ":".join(sref.upper().split(":")[:10])
		for k, v in mem.items():
			if ":".join(k.upper().split(":")[:10]) == head:
				e = v
				break
	return e


def usualText(e):
	if not e or not e.get("avg"):
		return ""
	try:
		from Components.Converter.NGBitrate import rate, verdict, QUALITY
	except Exception:
		return ""
	w, h, codec = e.get("w") or 0, e.get("h") or 0, e.get("codec")
	cname = codec if isinstance(codec, str) else ""
	q, _bpp = verdict(e["avg"], w, h, 25, codec)
	parts = ["عادةً " + rate(e["avg"])]
	if w and h:
		parts.append("%dx%d" % (w, h))
	if cname:
		parts.append(cname)
	t = " ".join(parts)
	return t + (" (%s)" % QUALITY[q] if q in QUALITY else "")


def orbital(pos):
	try:
		pos = int(pos)
	except (TypeError, ValueError):
		return ""
	if pos <= 0 or pos >= 3600:
		return ""
	text = "%.1f°W" % ((3600 - pos) / 10.0) if pos > 1800 else "%.1f°E" % (pos / 10.0)
	try:
		from Components.NimManager import nimmanager
		name = nimmanager.getSatName(pos)
		if name:
			name = name.split("(")[0].replace(text.replace("°", ""), "").strip(" -")
			for t in (text[:-1] + "E", text[:-1] + "W"):
				name = name.replace(t.replace("°", ""), "").strip()
			if name and len(name) <= 24:
				text += " " + name
	except Exception:
		pass
	return text


def tuning(tp):
	try:
		ttype = tp.get("tuner_type", "")
		freq = int(tp.get("frequency") or 0)
		if ttype == "DVB-S":
			parts = ["%d %s %d %s" % (freq // 1000, POL.get(tp.get("polarization"), "?"), int(tp.get("symbol_rate") or 0) // 1000,
				FEC.get(tp.get("fec_inner"), "")), ("DVB-S2" if tp.get("system") == 1 else "DVB-S") + (" " + MOD[tp.get("modulation")] if tp.get("modulation") in MOD else "")]
			return SEP.join(p.strip() for p in parts)
		if ttype in ("DVB-C", "DVB-T", "ATSC"):
			mhz = freq / 1000.0 if freq > 100000 else freq
			mhz = mhz / 1000.0 if mhz > 10000 else mhz
			return "%s  %.1f MHz" % (ttype, mhz)
	except Exception:
		pass
	return ""


class NGServiceTp(Converter):
	def __init__(self, arg):
		Converter.__init__(self, arg)
		self.mode = (arg or "Line").strip()

	def ref(self):
		src = self.source
		ref = getattr(src, "service", None)
		if isinstance(ref, eServiceReference):
			return ref
		ref = getattr(src, "serviceref", None)
		return ref if isinstance(ref, eServiceReference) else None

	@cached
	def getText(self):
		ref = self.ref()
		if ref is None or ref.flags & eServiceReference.isDirectory or ref.flags & eServiceReference.isMarker:
			return ""
		try:
			info = eServiceCenter.getInstance().info(ref)
		except Exception:
			info = None
		path = ref.getPath() or ""
		stream = "://" in path or "%3a//" in ref.toString().lower()
		m = self.mode
		try:
			if m in ("Line", "Tuning", "Orbital"):
				if stream:
					host = path.split("://", 1)[-1].split("/", 1)[0].split("@")[-1] if "://" in path else ""
					return ("IPTV" + (SEP + host if host else "")) if m != "Orbital" else ""
				tp = info and info.getInfoObject(ref, iServiceInformation.sTransponderData)
				if not tp:
					return ""
				t, o = tuning(tp), orbital(tp.get("orbital_position"))
				return {"Tuning": t, "Orbital": o}.get(m, SEP.join(p for p in (t, o) if p))
			if m in ("Tech", "Crypt", "Usual"):
				parts = []
				if m in ("Tech", "Crypt") and not stream:
					caids = None
					try:
						caids = info and info.getInfoObject(ref, iServiceInformation.sCAIDs)
					except Exception:
						caids = None
					if not caids:
						caids = lamedbCaids().get(_key(ref.getUnsignedData(1), ref.getUnsignedData(2), ref.getUnsignedData(3), ref.getUnsignedData(4)))
					names = systems(caids if isinstance(caids, (list, tuple)) else [])
					if names:
						parts.append(" · ".join(names[:4]))
				if m in ("Tech", "Usual"):
					u = usualText(usual(ref.toString()))
					if u:
						parts.append(u)
				return SEP.join(parts)
			parts = []
			if m in ("Details", "Provider"):
				prov = info.getInfoString(ref, iServiceInformation.sProvider) if info else ""
				if m == "Provider":
					return prov or ""
				if prov:
					parts.append(prov)
			if m in ("Details", "Type"):
				kind = "IPTV" if stream else TYPES.get(ref.getData(0), "")
				if m == "Type":
					return kind
				if kind:
					parts.append(kind)
			if m in ("Details", "Ids") and not stream:
				sid, tsid, onid = ref.getUnsignedData(1), ref.getUnsignedData(2), ref.getUnsignedData(3)
				ids = SEP.join(p for p in (sid and "SID %d" % sid, tsid and "TS %d" % tsid, onid and "ON %d" % onid) if p)
				if m == "Ids":
					return ids
				if ids:
					parts.append(ids)
			return SEP.join(parts)
		except Exception:
			return ""

	text = property(getText)
