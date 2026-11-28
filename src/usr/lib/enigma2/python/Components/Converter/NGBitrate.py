# -*- coding: utf-8 -*-
# NileGlass FHD - video / audio bitrate of the playing service.
#
# The service measures the rate itself (iServiceInformation.sVideoBitrate /
# sAudioBitrate, DVB and IPTV alike).  One engine reads it: once a second while
# a widget shows it, every 3 s otherwise (a few C++ calls, no files) - that is
# what the channel memory and the "no picture" note need.  On an image
# without those counters it shows nothing - never an error.
#
#   Compact                      "V 5.6 Mb/s · A 190 kb/s"
#   Badge                        "5.6 Mb/s · ممتاز"   (Badge.good / .ok / .low: text only in that class,
#                                Badge.none: the rate alone when the picture size is unknown)
#   Video / Audio                "5.6 Mb/s" / "190 kb/s"
#   VideoStats / AudioStats      "5.6 Mb/s   (1.4 - 11.5, avg 5.5)"
#   video.cur / .min / .max / .avg (and audio.*)  "5.6"  (Mb/s; audio in kb/s)
#   Quality                      "ممتاز" / "كويس" / "ضعيف"   (Quality.good / .ok / .low)
#   Format                       "1920x1080 · 25 fps · H.264 · 0.11 بت/نقطة"
#   Usual                        "أقل من المعتاد بـ 30%" (this channel's own average of earlier days)
#   Best                         "نسخة أعلى جودة: 11.2 Mb/s على 7.0E"
#   Graph                        for the NGBitrateGraph renderer (last 60 s)
#   Bool (with ConditionalShowHide) True when a rate is known
#
# Quality is judged by the bits per picture point (rate / width x height x
# frames), so it fits the resolution and the codec: HEVC needs about 0.6 of
# H.264, MPEG-2 about twice.

import collections
import json
import os
import threading
import time

from enigma import eTimer, iServiceInformation

import NavigationInstance
from Components.Converter.Converter import Converter
from Components.Element import cached

S_VIDEO = getattr(iServiceInformation, "sVideoBitrate", None)
S_AUDIO = getattr(iServiceInformation, "sAudioBitrate", None)
MIN_VALID = (100, 8)    # kbit/s below this are gaps in the data, not the rate
SMOOTH = 5              # seconds averaged for the "current" value
MEMORY = "/etc/enigma2/NileGlass_FHD/bitrate.json"
KEEP = 600              # channels remembered
NEED = 30               # readings before a channel's average is kept
ZERO_AFTER = 8          # seconds without video before the note

CODECS = {0: "MPEG-2", 1: "H.264", 2: "MPEG-1", 3: "MPEG-4", 4: "VC-1", 5: "VC-1", 6: "H.265", 7: "H.265", 17: "H.265"}
FACTOR = {"MPEG-2": 2.0, "MPEG-1": 2.0, "H.265": 0.6}
GOOD, OK_ = 0.14, 0.08    # bits per point for H.264
QUALITY = {"good": "ممتاز", "ok": "كويس", "low": "ضعيف"}


def conf(key, default=True):
	try:
		from Components.NileGlassCore import confBool
		return confBool("extras", key, default)
	except Exception:
		return default


def mb(kbps):
	return "%.1f" % (kbps / 1000.0)


def rate(kbps):
	return ("%s Mb/s" % mb(kbps)) if kbps >= 1000 else ("%d kb/s" % kbps)


def verdict(kbps, w, h, fps, codec):
	"""-> ('good' | 'ok' | 'low' | None, bits per point)"""
	if not kbps or not w or not h:
		return None, 0.0
	fps = fps if fps and fps > 1 else 25.0
	bpp = kbps * 1000.0 / (w * h * fps)
	f = FACTOR.get(codec, 1.0)
	if bpp >= GOOD * f:
		return "good", bpp
	if bpp >= OK_ * f:
		return "ok", bpp
	return "low", bpp


def norm(name):
	n = (name or "").lower()
	for x in (" hd", " fhd", " uhd", " 4k", " sd", "+", "-", "_", "."):
		n = n.replace(x, " ")
	return " ".join(n.split())


def orbital(sref):
	"""1:0:19:...:<ns>:... -> '7.0E' (DVB-S only)"""
	try:
		ns = int(sref.split(":")[6], 16)
		pos = ns >> 16
		if pos in (0xEEEE, 0xFFFF) or not 0 < pos <= 3600:      # DVB-T / DVB-C / IPTV
			return ""
		return ("%.1fE" % (pos / 10.0)) if pos <= 1800 else ("%.1fW" % ((3600 - pos) / 10.0))
	except Exception:
		return ""


class Memory:
	"""each channel's video average of earlier days: {sref: {name, avg, n, w, h, codec, seen}}"""
	def __init__(self, path=MEMORY):
		self.path = path
		self.data = None

	def load(self):
		if self.data is None:
			try:
				with open(self.path, encoding="utf-8") as f:
					self.data = json.load(f)
			except Exception:
				self.data = {}
		return self.data

	def get(self, sref):
		return self.load().get(sref)

	def update(self, sref, name, avg, w, h, codec, now=None):
		d = self.load()
		e = d.get(sref)
		if e:
			n = min(e.get("n", 1), 9)              # a running average that keeps moving
			e["avg"] = int((e["avg"] * n + avg) / (n + 1))
			e["n"] = e.get("n", 1) + 1
		else:
			e = d[sref] = {"avg": int(avg), "n": 1}
		e.update(name=name, w=w, h=h, codec=codec, seen=int(now or time.time()))
		if len(d) > KEEP:
			for k in sorted(d, key=lambda k: d[k].get("seen", 0))[:len(d) - KEEP]:
				del d[k]
		self.save()

	def save(self):
		data = json.dumps(self.data, ensure_ascii=False)

		def write():
			try:
				os.makedirs(os.path.dirname(self.path), exist_ok=True)
				tmp = self.path + ".tmp"
				with open(tmp, "w", encoding="utf-8") as f:
					f.write(data)
				os.replace(tmp, self.path)
			except Exception as err:
				print("[NGBitrate] memory:", err)
		threading.Thread(target=write, name="NileGlass-bitrate-save", daemon=True).start()

	def best(self, sref, name, usual):
		"""a copy of the same channel on another satellite / frequency that was clearly better"""
		key = norm(name)
		if not key:
			return None
		top = None
		for k, e in self.load().items():
			if k != sref and norm(e.get("name")) == key and e.get("avg", 0) > (usual or 0) * 1.15:
				if top is None or e["avg"] > top[1]["avg"]:
					top = (k, e)
		return top

	def ranking(self):
		"""[(avg, verdict, name, format)] best first"""
		out = []
		for k, e in self.load().items():
			cls, _bpp = verdict(e.get("avg", 0), e.get("w"), e.get("h"), 25.0, e.get("codec"))
			fmt = ("%sp" % e["h"] if e.get("h") else "") + ((" " + e["codec"]) if e.get("codec") else "")
			out.append((e.get("avg", 0), cls, e.get("name") or "?", fmt.strip(), orbital(k)))
		return sorted(out, key=lambda r: -r[0])


class _Stats:
	def __init__(self):
		self.reset()

	def reset(self):
		self.hist = []
		self.cur = self.min = self.max = 0
		self.total = self.count = 0

	def add(self, val, idx):
		if val < MIN_VALID[idx]:
			return False
		self.hist.append(val)
		del self.hist[:-SMOOTH]
		self.cur = sum(self.hist) // len(self.hist)
		self.min = val if not self.min else min(self.min, val)
		self.max = max(self.max, val)
		self.total += val
		self.count += 1
		return True

	@property
	def avg(self):
		return self.total // self.count if self.count else 0


class _Engine:
	def __init__(self):
		self.users = []
		self.sref = None
		self.name = ""
		self.fmt = (0, 0, 0.0, "")              # width, height, frames/s, codec
		self.stats = (_Stats(), _Stats())
		self.graph = collections.deque(maxlen=60)
		self.lastVideo = 0.0
		self.zapped = 0.0
		self.warned = False
		self.memory = Memory()
		self.timer = eTimer()
		self.timer.callback.append(self.poll)
		self.background = False

	# ---- running: fast while shown, slow in the background (memory, note)
	def interval(self):
		return 1000 if self.users else 3000

	def kick(self):
		if S_VIDEO is None:
			return
		want = self.users or self.background
		if not want:
			self.timer.stop()
			return
		self.timer.start(self.interval(), False)

	def startBackground(self):
		self.background = conf("bitrate_memory", True) or conf("bitrate_alert", True)
		self.kick()

	def attach(self, user):
		if user not in self.users:
			self.users.append(user)
			self.kick()

	def detach(self, user):
		if user in self.users:
			self.users.remove(user)
			self.kick()

	def leave(self):
		"""zapped away: keep the channel's average"""
		v = self.stats[0]
		if self.sref and v.count >= NEED and conf("bitrate_memory", True) and not isFile(self.sref):
			w, h, _fps, codec = self.fmt
			try:
				self.memory.update(self.sref, self.name, v.avg, w, h, codec)
			except Exception as err:
				print("[NGBitrate] memory:", err)

	def poll(self):
		try:
			service = NavigationInstance.instance.getCurrentService()
			info = service and service.info()
			if not info:
				return
			sref = info.getInfoString(iServiceInformation.sServiceref)
			now = time.monotonic()
			if sref != self.sref:
				self.leave()
				self.sref = sref
				self.name = info.getName() or ""
				for s in self.stats:
					s.reset()
				self.graph.clear()
				self.zapped = now
				self.lastVideo = 0.0
				self.warned = False
				self.notify()
			v = info.getInfo(S_VIDEO)
			a = info.getInfo(S_AUDIO)
			got = self.stats[0].add(v, 0)
			if got:
				self.lastVideo = now
				if not self.fmt[0] or self.stats[0].count % 10 == 1:
					self.fmt = videoFormat(info)
			if self.users:
				self.graph.append(v if v >= MIN_VALID[0] else 0)
			if got | self.stats[1].add(a, 1):
				self.notify()
			self.checkZero(service, now)
		except Exception as err:
			print("[NGBitrate]", err)
			self.timer.stop()

	def checkZero(self, service, now):
		"""live TV that had a picture: no video data for a while -> one short note per channel"""
		if self.warned or not self.lastVideo or now - self.lastVideo < ZERO_AFTER or self.stats[0].count < 10:
			return
		if not conf("bitrate_alert", True) or isFile(self.sref) or not self.sref.startswith("1:"):
			return
		try:
			from Screens.Standby import inStandby
			if inStandby:
				return
			ts = service.timeshift()
			if ts and ts.isTimeshiftActive():
				return
		except Exception:
			pass
		self.warned = True
		body = "ممكن الإشارة ضعفت، أو التشفير وقف، أو القناة نفسها وقفت البث."
		title = "مفيش بيانات صورة من %s من %d ثواني" % (self.name or "القناة", int(now - self.lastVideo))
		try:
			from Components import NileGlassNotices as N
			N.add("معدل البت", title, body, "warn", True, "zero:%s:%d" % (self.sref, int(time.time())))
		except Exception:
			try:
				from Tools import Notifications
				from Screens.MessageBox import MessageBox
				Notifications.AddPopup(title + "\n" + body, MessageBox.TYPE_WARNING, 8, "NGBitrateZero")
			except Exception as err:
				print("[NGBitrate] note:", err)

	def notify(self):
		for user in self.users[:]:
			user.refresh()

	# ---- what the widgets show
	def quality(self):
		w, h, fps, codec = self.fmt
		return verdict(self.stats[0].cur, w, h, fps, codec)

	def usual(self):
		e = self.memory.get(self.sref) if self.sref else None
		if not e or self.stats[0].count < 15:
			return None, e
		pct = (self.stats[0].avg - e["avg"]) * 100 // max(1, e["avg"])
		return pct, e


def isFile(sref):
	parts = (sref or "").split(":")
	return len(parts) > 10 and parts[10].startswith("/")


def videoFormat(info):
	def get(attr):
		k = getattr(iServiceInformation, attr, None)
		v = info.getInfo(k) if k is not None else -1
		return v if v and v > 0 else 0
	w, h = get("sVideoWidth"), get("sVideoHeight")
	fr = get("sFrameRate")
	fps = fr / 1000.0 if fr > 1000 else float(fr or 0)
	t = getattr(iServiceInformation, "sVideoType", None)
	codec = CODECS.get(info.getInfo(t), "") if t is not None else ""
	return w, h, fps, codec


engine = _Engine()


def startBackground():
	"""from the skin's sessionstart: the channel memory and the 'no picture' note"""
	engine.startBackground()


class NGBitrate(Converter):
	def __init__(self, arg):
		Converter.__init__(self, arg)
		self.kind = arg.strip().lower() or "compact"

	def refresh(self):
		Converter.changed(self, (self.CHANGED_POLL,))

	@property
	def history(self):
		return list(engine.graph)

	@property
	def usualAvg(self):
		e = engine.memory.get(engine.sref) if engine.sref else None
		return e["avg"] if e else 0

	@cached
	def getText(self):
		v, a = engine.stats
		k = self.kind
		if k == "video":
			return rate(v.cur) if v.cur else ""
		if k == "audio":
			return "%d kb/s" % a.cur if a.cur else ""
		if k in ("videostats", "audiostats"):
			s = v if k == "videostats" else a
			if not s.cur:
				return ""
			if k == "videostats":
				return "%s   (%s - %s, avg %s)" % (rate(s.cur), mb(s.min), mb(s.max), mb(s.avg))
			return "%d kb/s   (%d - %d, avg %d)" % (s.cur, s.min, s.max, s.avg)
		if k.startswith("video.") or k.startswith("audio."):
			which, field = k.split(".", 1)
			st = v if which == "video" else a
			val = getattr(st, field, 0) if field in ("cur", "min", "max", "avg") else 0
			if not val:
				return "-"
			return mb(val) if which == "video" else "%d" % val
		if k.startswith("quality") or k.startswith("badge"):
			cls, _bpp = engine.quality()
			want = k.split(".", 1)[1] if "." in k else None
			if want == "none":             # no picture size known (some streams): the rate alone
				return ("V " + rate(v.cur)) if v.cur and not cls else ""
			if not cls or (want and want != cls):
				return ""
			if k.startswith("quality"):
				return QUALITY[cls]
			return "%s Mb/s · %s" % (mb(v.cur), QUALITY[cls])
		if k == "format":
			w, h, fps, codec = engine.fmt
			if not h:
				return ""
			_cls, bpp = engine.quality()
			parts = ["%dx%d" % (w, h), ("%g fps" % round(fps, 2)) if fps else "", codec]
			if bpp:
				parts.append("%.2f بت/نقطة" % bpp)
			return "  ·  ".join(p for p in parts if p)
		if k == "usual":
			pct, e = engine.usual()
			if pct is None:
				return "" if e else ("أول مرة نقيس القناة دي" if v.count >= NEED else "")
			if abs(pct) < 15:
				return "زي المعتاد (%s Mb/s)" % mb(e["avg"])
			return "%s من المعتاد بـ %d%%   (المعتاد %s Mb/s)" % ("أعلى" if pct > 0 else "أقل", abs(pct), mb(e["avg"]))
		if k == "best":
			e = engine.memory.get(engine.sref) if engine.sref else None
			usual = e["avg"] if e else v.avg
			top = engine.memory.best(engine.sref, engine.name, usual) if engine.sref else None
			if not top:
				return ""
			sat = orbital(top[0])
			return "نسخة أعلى جودة: %s Mb/s%s" % (mb(top[1]["avg"]), (" على " + sat) if sat else "")
		if k == "graph":
			return ""
		parts = []
		if v.cur:
			parts.append("V " + rate(v.cur))
		if a.cur:
			parts.append("A " + rate(a.cur))
		return "  ·  ".join(parts)

	text = property(getText)

	@cached
	def getBoolean(self):
		v, a = engine.stats
		if self.kind.startswith("video"):
			return v.cur > 0
		if self.kind.startswith("audio"):
			return a.cur > 0
		return v.cur > 0 or a.cur > 0

	boolean = property(getBoolean)

	def changed(self, what):
		if what[0] == self.CHANGED_CLEAR:
			engine.detach(self)
		elif what[0] != self.CHANGED_POLL and not self.suspended:
			engine.attach(self)
		Converter.changed(self, what)

	def doSuspend(self, suspended):
		if suspended:
			engine.detach(self)
		else:
			engine.attach(self)

	def destroy(self):
		engine.detach(self)
		Converter.destroy(self)
