# -*- coding: utf-8 -*-
# NileGlass FHD - the tuners: which one is showing this channel, which are busy
# (recording / streaming / picture-in-picture), which are free.
#   <widget source="session.FrontendInfo" render="Label"><convert type="NGTuners">This</convert></widget>  -> "A  (DVB-S2)"
#   Others  -> "مشغول: B   ·   فاضي: C، D"
# From the image's own tuner list and the busy mask; nothing is read from files.

from Components.Converter.Converter import Converter
from Components.Element import cached


def slots():
	"""[(slot number, letter, short type)] of the tuners that are in use (configured)"""
	try:
		from Components.NimManager import nimmanager
		out = []
		for n in nimmanager.nim_slots:
			if getattr(n, "enabled", True):
				kind = ""
				try:
					kind = n.getType() or ""
				except Exception:
					pass
				out.append((n.slot, chr(ord("A") + n.slot), kind))
		return out
	except Exception:
		return []


def currentSlot():
	"""the tuner of what is playing, when the source does not say (a FrontendStatus)"""
	try:
		import NavigationInstance
		service = NavigationInstance.instance.getCurrentService()
		fe = service and service.frontendInfo()
		data = fe and fe.getFrontendData()
		n = data and data.get("tuner_number")
		return n if isinstance(n, int) and n >= 0 else None
	except Exception:
		return None


def describe(slotList, active, mask):
	"""-> (this tuner text, the others text)"""
	this, busy, free = "", [], []
	for slot, letter, kind in slotList:
		if slot == active:
			this = "%s%s" % (letter, ("  (%s)" % kind) if kind else "")
		elif mask & (1 << slot):
			busy.append(letter)
		else:
			free.append(letter)
	parts = []
	if busy:
		parts.append("مشغول: %s" % "، ".join(busy))
	if free:
		parts.append("فاضي: %s" % "، ".join(free))
	return this, "   ·   ".join(parts)


class NGTuners(Converter):
	def __init__(self, arg):
		Converter.__init__(self, arg)
		self.kind = (arg or "This").strip().lower()

	@cached
	def getText(self):
		src = self.source
		active = getattr(src, "slot_number", None)
		mask = getattr(src, "tuner_mask", 0) or 0
		if active is None:
			active = currentSlot()
		this, others = describe(slots(), active if active is not None else -1, mask)
		if self.kind == "others":
			return others
		return this or ("—" if active is None else chr(ord("A") + int(active)))

	text = property(getText)
