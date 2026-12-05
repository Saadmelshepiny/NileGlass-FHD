# -*- coding: utf-8 -*-
# NileGlass FHD - what goes out of the HDMI socket, as the box reports it:
#   <convert type="NGOutput">Line</convert>  -> "1080p50  ·  YCbCr  ·  10 بت  ·  HDR تلقائي  ·  Dolby يعدّي للتلفزيون"
#   Mode / Color / Depth / Hdr / Audio : the single parts
# Only what /proc/stb gives on this box; a part it does not have is left out.
# Read every 5 s while shown.

from Components.Converter.Converter import Converter
from Components.Converter.NGPoll import NGPoll as Poll
from Components.Element import cached

FILES = {"mode": "/proc/stb/video/videomode", "color": "/proc/stb/video/hdmi_colorspace", "depth": "/proc/stb/video/hdmi_colordepth",
	"hdr": "/proc/stb/video/hdmi_hdrtype", "ac3": "/proc/stb/audio/ac3", "aac": "/proc/stb/audio/aac"}
AUDIO = {"downmix": "يتحوّل ستيريو", "passthrough": "يعدّي للتلفزيون", "multichannel": "متعدد القنوات", "force_ac3": "يتحوّل AC3", "force_dts": "يتحوّل DTS", "hdmi_best": "أفضل صيغة للتلفزيون"}
HDR = {"auto": "تلقائي", "none": "مقفول", "hdr10": "HDR10", "hlg": "HLG", "dolby": "Dolby Vision", "dolbyvision": "Dolby Vision"}


def read(name, root=""):
	try:
		with open(root + FILES[name]) as f:
			return f.read().strip().split()[0]
	except Exception:
		return ""


def parts(root=""):
	mode = read("mode", root)
	color = read("color", root)
	depth = read("depth", root)
	hdr = read("hdr", root)
	ac3 = read("ac3", root)
	out = {}
	if mode:
		out["mode"] = mode
	if color:
		out["color"] = {"Edid(Auto)": "تلقائي", "auto": "تلقائي", "Hdmi_Rgb": "RGB", "422": "YCbCr 4:2:2", "444": "YCbCr 4:4:4", "420": "YCbCr 4:2:0"}.get(color, color)
	if depth:
		d = depth.replace("bit", "").replace("auto", "")
		out["depth"] = ("%s بت" % d) if d.isdigit() else "عمق تلقائي"
	if hdr:
		out["hdr"] = "HDR %s" % HDR.get(hdr.lower(), hdr)
	if ac3:
		out["audio"] = "Dolby %s" % AUDIO.get(ac3.lower(), ac3)
	return out


class NGOutput(Poll, Converter):
	def __init__(self, arg):
		Converter.__init__(self, arg)
		Poll.__init__(self)
		self.kind = (arg or "Line").strip().lower()
		self.poll_interval = 5000
		self.poll_enabled = True

	@cached
	def getText(self):
		p = parts()
		if self.kind == "line":
			return "  ·  ".join(p[k] for k in ("mode", "color", "depth", "hdr", "audio") if k in p)
		return p.get(self.kind, "")

	text = property(getText)
