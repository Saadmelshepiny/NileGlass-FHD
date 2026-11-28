# -*- coding: utf-8 -*-
# NileGlass FHD - plugin status files and the notices (Components/NileGlassNotices.py).
#   <convert type="NGStatus">Badge</convert>   "EPG 45%"   (fresh badges of plugins, the worst first)
#   <convert type="NGStatus">Unread</convert>  "إشعارات: 2"  (nothing when all are read)
#   <convert type="NGStatus">Text</convert>    "SaadEPG: تحديث الدليل 45%   ·   ..."
# Read every 15 s, only while shown (tiny files in RAM).

from Components.Converter.Converter import Converter
from Components.Converter.NGPoll import NGPoll as Poll
from Components.Element import cached

try:
	from Components import NileGlassNotices as N
except Exception:
	N = None


class NGStatus(Poll, Converter):
	def __init__(self, arg):
		Converter.__init__(self, arg)
		Poll.__init__(self)
		self.kind = (arg or "Badge").strip().lower()
		self.poll_interval = 15000
		self.poll_enabled = True

	@cached
	def getText(self):
		if N is None:
			return ""
		try:
			if self.kind == "unread":
				n = N.unread()
				return "إشعارات: %d" % n if n else ""
			if self.kind == "text":
				return "   ·   ".join("%s: %s" % (d.get("name"), d.get("text")) for d in N.statuses() if d["_fresh"] and d.get("text"))[:200]
			return "  ".join(N.badges(limit=1))
		except Exception:
			return ""

	text = property(getText)
