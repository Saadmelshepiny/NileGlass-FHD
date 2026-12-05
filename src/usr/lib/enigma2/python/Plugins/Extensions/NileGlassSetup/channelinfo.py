# -*- coding: utf-8 -*-
# NileGlass FHD - everything about the channel that is playing, on one screen:
# signal (SNR / AGC rings, lock), transponder, picture and sound (codec, size,
# frames, bitrate), decoding (system, line, time), the service's numbers.
# Every value comes from the skin's converters; this screen only opens and closes.

from Components.ActionMap import ActionMap
from Components.Sources.StaticText import StaticText
from Screens.Screen import Screen


class NileGlassChannelInfo(Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		self.skinName = "NileGlassChannelInfo"
		self.setTitle("معلومات القناة")
		self["key_red"] = StaticText("إغلاق")
		self["key_green"] = StaticText("صورة للشاشة")
		self["key_yellow"] = StaticText("معدل البت")
		self["key_blue"] = StaticText("مركز الإيمو")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.close, "cancel": self.close, "red": self.close,
			"green": self.shot, "yellow": self.bitrate, "blue": self.emu,
		}, -1)

	def shot(self):
		"""a picture of this screen as it is (to send the details to someone)"""
		from .capture import background, _shotsJob
		background(_shotsJob, 1)

	def bitrate(self):
		from .cambar import NileGlassBitrate
		self.session.open(NileGlassBitrate)

	def emu(self):
		from .camcenter import NileGlassCamCenter
		self.session.open(NileGlassCamCenter)
