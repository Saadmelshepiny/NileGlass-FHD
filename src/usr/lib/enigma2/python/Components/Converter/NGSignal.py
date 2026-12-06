# -*- coding: utf-8 -*-
# NileGlass FHD - the signal over time, for aligning the dish.
#   <widget source="signal" render="NGBitrateGraph" ...><convert type="NGSignal">Graph</convert></widget>
#   <convert type="NGSignal">Best</convert>   -> "أحسن قراءة: 78 %"
#   <convert type="NGSignal">Trend</convert>  -> "بيعلى" / "بيقل" / "ثابت"
# Every reading of the source (a FrontendStatus) is kept: the last 60, and the
# best since the screen opened (or since reset()).

import collections
import time

from Components.Converter.Converter import Converter
from Components.Element import cached

_store = {"hist": collections.deque(maxlen=60), "best": 0, "last": 0.0}


def reset():
	_store["hist"].clear()
	_store["best"] = 0
	_store["last"] = 0.0


def add(percent, now=None):
	now = now or time.monotonic()
	if now - _store["last"] < 0.2:          # several widgets read the same source
		return
	_store["last"] = now
	_store["hist"].append(percent)
	_store["best"] = max(_store["best"], percent)


def trend():
	h = list(_store["hist"])
	if h and h[-1] <= 0:
		return "مفيش إشارة"
	if len(h) < 6:
		return ""
	a, b = sum(h[-6:-3]) / 3.0, sum(h[-3:]) / 3.0
	if b - a >= 2:
		return "بيعلى"
	if a - b >= 2:
		return "بيقل"
	return "ثابت"


class NGSignal(Converter):
	def __init__(self, arg):
		Converter.__init__(self, arg)
		self.kind = (arg or "Graph").strip().lower()

	def changed(self, what):
		try:
			snr = getattr(self.source, "snr", None)
			if snr is not None:
				add(int(snr * 100 / 65535))
		except Exception:
			pass
		Converter.changed(self, what)

	@property
	def history(self):
		return list(_store["hist"])

	@property
	def usualAvg(self):
		return _store["best"]

	@cached
	def getText(self):
		if self.kind == "best":
			return "أحسن قراءة: %d %%" % _store["best"] if _store["best"] else ""
		if self.kind == "trend":
			return trend()
		return ""

	text = property(getText)
