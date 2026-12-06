# -*- coding: utf-8 -*-
# NileGlass FHD - the last minute of a value as bars: the video bitrate (one per
# second), the ECM times, the signal while aligning the dish.
#   <widget source="session.CurrentService" render="NGBitrateGraph" position=".." size="900,120"
#       barColor="#2ec4e6" dropColor="#f0c419" emptyColor="#e23b3b" backColor="#101820" lineColor="#5a6470">
#       <convert type="NGBitrate">Graph</convert>
#   </widget>
# A bar under half of the channel's average is drawn in the drop colour, a second
# with no data in the empty colour; the thin line is this channel's usual average
# (from earlier days) when it is known.  Drawn only when a new second arrives.

import time

from enigma import eCanvas, eRect, eSize, gRGB

from Components.Renderer.Renderer import Renderer


def _col(v, default):
	try:
		v = (v or "").strip()
		if v.startswith("#"):
			n = int(v[1:], 16)
			return n if len(v) > 7 else n          # #aarrggbb or #rrggbb (alpha 00 = solid)
	except ValueError:
		pass
	return default


class NGBitrateGraph(Renderer):
	GUI_WIDGET = eCanvas

	def __init__(self):
		Renderer.__init__(self)
		self.size = (900, 120)
		self.colors = {"bar": 0x2ec4e6, "drop": 0xf0c419, "empty": 0xe23b3b, "back": 0x101820, "line": 0x5a6470}
		self.last = None
		self.drawn = 0.0
		self.mode = "low"          # "low": bars under half the average are marked; "high": bars over 1.5 x (slow ECM answers)

	def applySkin(self, desktop, parent):
		attribs = []
		for (attrib, value) in self.skinAttributes or []:
			if attrib == "mode":
				self.mode = value.strip().lower()
			elif attrib in ("barColor", "dropColor", "emptyColor", "backColor", "lineColor"):
				self.colors[attrib[:-5]] = _col(value, self.colors[attrib[:-5]])
			else:
				if attrib == "size":
					try:
						x, y = value.split(",")
						self.size = (int(x), int(y))
					except ValueError:
						pass
				attribs.append((attrib, value))
		self.skinAttributes = attribs
		ret = Renderer.applySkin(self, desktop, parent)
		# postWidgetCreate runs before the skin is applied: make the canvas the skin's size
		if self.instance:
			self.instance.setSize(eSize(*self.size))
			self.last = None
			self.draw()
		return ret

	def postWidgetCreate(self, instance):
		instance.setSize(eSize(*self.size))
		self.last = None
		self.draw()

	def changed(self, what):
		self.draw()

	def draw(self):
		if not self.instance or self.source is None:
			return
		try:
			hist = list(getattr(self.source, "history", []) or [])
			usual = getattr(self.source, "usualAvg", 0) or 0
		except Exception:
			return
		key = (len(hist), hist[-1] if hist else None, usual)
		if key == self.last:
			return
		now = time.monotonic()
		if self.last is not None and now - self.drawn < 0.5:      # at most twice a second
			return
		self.last = key
		self.drawn = now
		w, h = self.size
		c = self.instance
		# a new picture every time: drawing into the old one is not always shown
		# on the box (only the first picture was), a new one always repaints
		c.setSize(eSize(w, h))
		c.fillRect(eRect(0, 0, w, h), gRGB(self.colors["back"]))
		if not hist:
			return
		top = max(max(hist), usual, 1) * 1.1
		n = 60
		bw = max(2, w // n)
		valid = [x for x in hist if x > 0]
		avg = (sum(valid) / len(valid)) if valid else 0
		x0 = w - bw * len(hist)
		for i, val in enumerate(hist):
			x = x0 + i * bw
			if val <= 0:
				c.fillRect(eRect(x, h - 4, bw - 1, 4), gRGB(self.colors["empty"]))
				continue
			bh = max(2, int(h * val / top))
			marked = (val > avg * 1.5) if self.mode == "high" else (val < avg * 0.5)
			color = self.colors["drop"] if avg and marked else self.colors["bar"]
			c.fillRect(eRect(x, h - bh, bw - 1, bh), gRGB(color))
		if usual:
			y = h - int(h * usual / top)
			c.fillRect(eRect(0, max(0, y), w, 2), gRGB(self.colors["line"]))
