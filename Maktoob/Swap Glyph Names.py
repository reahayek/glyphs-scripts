# MenuTitle: Swap Glyph Names
# -*- coding: utf-8 -*-
from __future__ import division, print_function, unicode_literals
__doc__ = """
Swaps two glyphs, e.g. makes your drawn alternate 'a.001' the new default 'a'
(and the old 'a' becomes 'a.001').

- Font view: select exactly TWO glyphs and run the script. They swap right away.
- Edit tab: a small window opens. Type (or pick) the glyph you want the current
  glyph to swap with, then press Swap.

What happens: the two glyphs trade names and Unicode values. Everything inside
each glyph (all masters, brace/bracket layers, anchors, widths, kerning) stays
with its drawing. Ligatures and composites that use either glyph as a component
are re-pointed, so they keep showing exactly the same drawing as before.
Running the script again on the same pair swaps them back.
"""

import traceback
import vanilla
from GlyphsApp import Glyphs, Message

PREFIX = "com.reahayek.swapGlyphNames"
Glyphs.registerDefaults({
	PREFIX + ".lastPartner": "",
})


def uniqueTempName(font, base):
	n = 0
	while True:
		name = "%s.swaptmp%d" % (base, n)
		if font.glyphs[name] is None:
			return name
		n += 1


def swapGlyphs(font, glyphA, glyphB):
	"""Swap names and unicodes of two GSGlyph objects. Returns True on success."""
	nameA, nameB = glyphA.name, glyphB.name
	unicodesA = list(glyphA.unicodes) if glyphA.unicodes else []
	unicodesB = list(glyphB.unicodes) if glyphB.unicodes else []

	# Find every component in the font (ligatures, composites) that uses
	# either glyph, so it can keep showing the same drawing after the swap.
	compsA, compsB = [], []
	for g in font.glyphs:
		for layer in g.layers:
			for comp in layer.components:
				if comp.componentName == nameA:
					compsA.append(comp)
				elif comp.componentName == nameB:
					compsB.append(comp)

	font.disableUpdateInterface()
	try:
		# clear unicodes first so the two glyphs never share a code point
		glyphA.unicodes = None
		glyphB.unicodes = None

		glyphA.name = uniqueTempName(font, nameA)
		glyphB.name = nameA
		glyphA.name = nameB

		# Glyphs may auto-assign unicodes on rename; set them explicitly
		glyphB.unicodes = unicodesA if unicodesA else None
		glyphA.unicodes = unicodesB if unicodesB else None

		# re-point components so they still use the same drawing as before
		for comp in compsA:
			comp.componentName = nameB
		for comp in compsB:
			comp.componentName = nameA
	finally:
		font.enableUpdateInterface()

	ok = (glyphB.name == nameA and glyphA.name == nameB)
	print("%s  <->  %s" % (nameA, nameB))
	print("  '%s' is now the drawing that was '%s' (unicode: %s)" % (nameA, nameB, ", ".join(unicodesA) or "none"))
	print("  '%s' is now the drawing that was '%s' (unicode: %s)" % (nameB, nameA, ", ".join(unicodesB) or "none"))
	if compsA or compsB:
		print("  Components updated so other glyphs keep their drawing: %d (were '%s'), %d (were '%s')" % (len(compsA), nameA, len(compsB), nameB))
	if not ok:
		print("  WARNING: names did not end up as expected, please check both glyphs.")
	Glyphs.redraw()
	return ok


def suggestPartner(font, name):
	"""Guess the glyph to swap with: 'a.001' -> 'a', 'a' -> first 'a.xxx'."""
	if "." in name:
		base = name.rsplit(".", 1)[0]
		if font.glyphs[base] is not None:
			return base
	for g in font.glyphs:
		if g.name.startswith(name + "."):
			return g.name
	return ""


class SwapGlyphNames(object):
	"""Small window used when running from an Edit tab."""

	def __init__(self, font, glyph):
		self.font = font
		self.glyph = glyph

		names = [g.name for g in font.glyphs if g is not glyph]
		suggestion = suggestPartner(font, glyph.name)
		if not suggestion:
			last = Glyphs.defaults[PREFIX + ".lastPartner"] or ""
			suggestion = last if font.glyphs[last] is not None and last != glyph.name else ""

		self.w = vanilla.FloatingWindow((300, 112), "Swap Glyph Names")
		self.w.label = vanilla.TextBox((15, 12, -15, 17), "Swap  '%s'  with:" % glyph.name, sizeStyle="small")
		self.w.partner = vanilla.ComboBox((15, 34, -15, 21), names, completes=True, sizeStyle="small")
		self.w.partner.set(suggestion)
		self.w.cancelButton = vanilla.Button((-180, -35, -95, 20), "Cancel", sizeStyle="small", callback=self.Cancel)
		self.w.cancelButton.bind(chr(27), [])
		self.w.swapButton = vanilla.Button((-85, -35, -15, 20), "Swap", sizeStyle="small", callback=self.Main)
		self.w.setDefaultButton(self.w.swapButton)
		self.w.open()
		self.w.makeKey()

	def SavePreferences(self, sender=None):
		try:
			Glyphs.defaults[PREFIX + ".lastPartner"] = self.w.partner.get().strip()
			return True
		except Exception:
			print(traceback.format_exc())
			return False

	def Cancel(self, sender):
		self.w.close()

	def Main(self, sender):
		try:
			Glyphs.clearLog()
			self.SavePreferences()
			partnerName = self.w.partner.get().strip()

			if not partnerName:
				Message("Swap Glyph Names", "Please type the name of the glyph to swap with.", OKButton="OK")
				return
			partner = self.font.glyphs[partnerName]
			if partner is None:
				Message("Swap Glyph Names", "There is no glyph called '%s' in this font." % partnerName, OKButton="OK")
				return
			if partner is self.glyph:
				Message("Swap Glyph Names", "That is the same glyph. Pick a different one.", OKButton="OK")
				return

			print("Swap Glyph Names (Edit tab)\n")
			if swapGlyphs(self.font, self.glyph, partner):
				self.w.close()
		except Exception:
			Glyphs.showMacroWindow()
			print("Swap Glyph Names error:\n")
			print(traceback.format_exc())


def run():
	font = Glyphs.font
	if font is None:
		Message("Swap Glyph Names", "Please open a font first.", OKButton="OK")
		return

	# unique glyphs in the selection, keeping order
	glyphs = []
	for layer in font.selectedLayers or []:
		g = layer.parent
		if g is not None and g not in glyphs:
			glyphs.append(g)

	if font.currentTab is not None:
		# Edit tab: use the current glyph and ask for the partner
		if not glyphs:
			Message("Swap Glyph Names", "Put the cursor on (or select) the glyph you want to swap.", OKButton="OK")
			return
		SwapGlyphNames(font, glyphs[0])
		return

	# Font view: exactly two glyphs
	if len(glyphs) != 2:
		Message(
			"Swap Glyph Names",
			"Select exactly two glyphs in the font view (you have %d selected)." % len(glyphs),
			OKButton="OK",
		)
		return

	Glyphs.clearLog()
	print("Swap Glyph Names (Font view)\n")
	swapGlyphs(font, glyphs[0], glyphs[1])


try:
	run()
except Exception:
	Glyphs.showMacroWindow()
	print("Swap Glyph Names error:\n")
	print(traceback.format_exc())
