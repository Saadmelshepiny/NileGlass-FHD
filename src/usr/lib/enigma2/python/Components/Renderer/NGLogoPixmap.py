# -*- coding: utf-8 -*-
# NileGlass FHD - shows the picture file whose path the converter gives (NGLogo);
# hidden when there is none.  The picture is fitted into the widget, keeping its shape.
#   <widget source="session.CurrentService" render="NGLogoPixmap" position=".." size="320,74" alphatest="blend">
#       <convert type="PliExtraInfo">OrbitalPosition</convert><convert type="NGLogo">sat</convert>
#   </widget>

from enigma import ePixmap

from Components.Renderer.Renderer import Renderer
from Tools.LoadPixmap import LoadPixmap


class NGLogoPixmap(Renderer):
	GUI_WIDGET = ePixmap

	def __init__(self):
		Renderer.__init__(self)
		self.path = None

	def postWidgetCreate(self, instance):
		try:
			from enigma import BT_SCALE, BT_KEEP_ASPECT_RATIO, BT_HALIGN_CENTER, BT_VALIGN_CENTER
			instance.setPixmapScaleFlags(BT_SCALE | BT_KEEP_ASPECT_RATIO | BT_HALIGN_CENTER | BT_VALIGN_CENTER)
		except Exception:
			try:
				instance.setScale(1)
			except Exception:
				pass
		self.path = None
		self.changed(None)

	def changed(self, what):
		if not self.instance:
			return
		try:
			path = self.source.text or ""
		except Exception:
			path = ""
		if path == self.path:
			return
		self.path = path
		pix = LoadPixmap(path, cached=True) if path else None
		if pix:
			self.instance.setPixmap(pix)
			self.instance.show()
		else:
			self.instance.hide()
