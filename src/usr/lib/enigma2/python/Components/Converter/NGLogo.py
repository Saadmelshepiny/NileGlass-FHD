# -*- coding: utf-8 -*-
# NileGlass FHD - a logo from your folders instead of a text (Components/NileGlassLogos.py).
# Put it after the converter that gives the text:
#   picture: <convert type="PliExtraInfo">OrbitalPosition</convert><convert type="NGLogo">sat</convert>      render="NGLogoPixmap"
#   text   : <convert type="PliExtraInfo">OrbitalPosition</convert><convert type="NGLogo">sat,text</convert>  render="Label"
# The text one shows the text only when there is no logo for it.  Kinds: sat, provider, crypt.

from Components.Converter.Converter import Converter
from Components.Element import cached


class NGLogo(Converter):
	def __init__(self, arg):
		Converter.__init__(self, arg)
		parts = [p.strip() for p in (arg or "sat").split(",")]
		self.kind = parts[0] or "sat"
		self.asText = "text" in parts[1:]

	@cached
	def getText(self):
		try:
			text = self.source.text or ""
		except Exception:
			return ""
		try:
			from Components.NileGlassLogos import find
			path = find(self.kind, text)
		except Exception:
			path = ""
		if self.asText:
			return "" if path else text
		return path

	text = property(getText)
