# -*- coding: utf-8 -*-
# NileGlass FHD - the data behind the home screen and the search: files only,
# safe to run in a background thread (no enigma2 calls here).

import os
import re
import struct
import time

MOVIE_DIRS = ("/media/hdd/movie", "/media/usb/movie", "/media/mmc/movie", "/hdd/movie")
LAMEDB = ("/etc/enigma2/lamedb5", "/etc/enigma2/lamedb")
BOUQUET_DIR = "/etc/enigma2"


# ---------------------------------------------------------------- text
_tashkeel = re.compile("[ً-ْـ]")


def norm(text):
	"""for matching: lower case, no diacritics, one form of alef / ya / ta marbuta"""
	t = _tashkeel.sub("", (text or "").lower())
	for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
		t = t.replace(a, b)
	return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def matches(query, text):
	q = norm(query)
	return bool(q) and all(w in norm(text) for w in q.split())


def dur(seconds):
	seconds = int(seconds)
	h, m = seconds // 3600, seconds % 3600 // 60
	if h:
		return "%d س %d د" % (h, m) if m else "%d س" % h
	return "%d د" % max(1, m)


# ---------------------------------------------------------------- recordings
def movieDirs(extra=None):
	out = []
	for d in ([extra] if extra else []) + list(MOVIE_DIRS):
		if d and os.path.isdir(d) and os.path.realpath(d) not in [os.path.realpath(x) for x in out]:
			out.append(d)
	return out


def lastPosition(cutsPath):
	"""the 'last played' mark of a recording's .cuts file, in seconds (0 when none)"""
	try:
		with open(cutsPath, "rb") as f:
			data = f.read(12 * 400)
	except Exception:
		return 0
	last = 0
	for i in range(0, len(data) - 11, 12):
		pts, kind = struct.unpack(">QI", data[i:i + 12])
		if kind == 3:
			last = pts // 90000
	return last


def metaTitle(tsPath):
	"""the programme name from the .meta file (line 2), else the file name"""
	try:
		with open(tsPath + ".meta", encoding="utf-8", errors="ignore") as f:
			lines = f.read(4096).split("\n")
		if len(lines) > 1 and lines[1].strip():
			return lines[1].strip()
	except Exception:
		pass
	name = os.path.basename(tsPath).rsplit(".", 1)[0]
	parts = name.split(" - ", 2)
	return parts[-1] if len(parts) == 3 else name


def recordings(dirs, limit=400):
	"""[(path, title, mtime)] newest first, *.ts only, one level deep"""
	out = []
	for d in dirs:
		try:
			for e in os.scandir(d):
				if e.is_file() and e.name.endswith(".ts"):
					out.append((e.path, e.stat().st_mtime))
				elif e.is_dir() and not e.name.startswith("."):
					for e2 in os.scandir(e.path):
						if e2.is_file() and e2.name.endswith(".ts"):
							out.append((e2.path, e2.stat().st_mtime))
				if len(out) > limit * 2:
					break
		except Exception:
			continue
	out.sort(key=lambda x: -x[1])
	return [(p, metaTitle(p), m) for p, m in out[:limit]]


def continueWatching(dirs, limit=5):
	"""recordings stopped in the middle: [(path, title, seconds, when)], last watched first"""
	out = []
	for d in dirs:
		for root, dirnames, files in os.walk(d):
			dirnames[:] = [x for x in dirnames if not x.startswith(".")][:20]
			for f in files:
				if f.endswith(".ts.cuts"):
					cuts = os.path.join(root, f)
					sec = lastPosition(cuts)
					ts = cuts[:-5]
					if sec >= 60 and os.path.exists(ts):
						out.append((ts, metaTitle(ts), sec, os.path.getmtime(cuts)))
			if root.count(os.sep) - d.count(os.sep) >= 1:
				dirnames[:] = []
	out.sort(key=lambda x: -x[3])
	return out[:limit]


# ---------------------------------------------------------------- channels
def lamedbServices(paths=LAMEDB):
	"""[(ref, name, provider)] from lamedb (v4) or lamedb5"""
	for p in paths:
		if not os.path.isfile(p):
			continue
		try:
			with open(p, encoding="utf-8", errors="ignore") as f:
				text = f.read()
		except Exception:
			continue
		out = []
		if p.endswith("lamedb5"):
			# s:sid:ns:tsid:onid:type:number,"name",p:provider,...
			for m in re.finditer(r'^s:([0-9a-f]+):([0-9a-f]+):([0-9a-f]+):([0-9a-f]+):(\d+):\d+(?::\d+)?,"([^"]*)"(.*)$', text, re.M):
				sid, ns, tsid, onid, typ, name, rest = m.groups()
				prov = re.search(r"p:([^,]*)", rest)
				out.append((ref(sid, ns, tsid, onid, typ), name, prov.group(1) if prov else ""))
			return out
		sec = text.split("\nservices\n", 1)
		if len(sec) < 2:
			continue
		lines = sec[1].split("\n")
		i = 0
		while i + 2 < len(lines) and lines[i] != "end":
			p1 = lines[i].split(":")
			if len(p1) >= 5:
				sid, ns, tsid, onid, typ = p1[:5]
				prov = re.search(r"p:([^,]*)", lines[i + 2])
				out.append((ref(sid, ns, tsid, onid, typ), lines[i + 1], prov.group(1) if prov else ""))
			i += 3
		return out
	return []


def ref(sid, ns, tsid, onid, typ):
	return "1:0:%X:%X:%X:%X:%X:0:0:0:" % (int(typ), int(sid, 16), int(tsid, 16), int(onid, 16), int(ns, 16))


def bouquetRefs(folder=BOUQUET_DIR):
	"""the services that are in your TV / radio bouquets (upper-case ref heads)"""
	refs = set()
	try:
		names = [n for n in os.listdir(folder) if n.startswith("userbouquet.") and n.endswith((".tv", ".radio"))]
	except Exception:
		return refs
	for n in names:
		try:
			with open(os.path.join(folder, n), encoding="utf-8", errors="ignore") as f:
				for line in f:
					if line.startswith("#SERVICE 1:0:"):
						parts = line[9:].strip().split(":")
						if len(parts) >= 10:
							refs.add(":".join(parts[:10]).upper() + ":")
		except Exception:
			continue
	return refs


def searchChannels(query, services, inBouquets, limit=30):
	hits = [(r, n, p) for r, n, p in services if matches(query, n)]
	hits.sort(key=lambda x: (x[0].upper() not in inBouquets, not norm(x[1]).startswith(norm(query)), len(x[1])))
	return hits[:limit]


def searchRecordings(query, recs, limit=30):
	return [r for r in recs if matches(query, r[1]) or matches(query, os.path.basename(r[0]))][:limit]


def now():
	return time.time()
