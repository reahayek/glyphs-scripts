# MenuTitle: Replace Base Glyph in Ligatures
# -*- coding: utf-8 -*-
from __future__ import division, print_function, unicode_literals
__doc__ = """
Replaces one component with another across all selected ligatures (or any
composite glyphs), on every master and every brace/bracket layer.

1. Select the ligatures in the font view (or in an Edit tab).
2. Run the script. In the window, pick the component to replace (the list shows
   the components found in your selection) and type the glyph to use instead.
3. Press Replace. The window stays open, so you can select other ligatures
   and replace again. The selection is read each time you press Replace.

Position, scale and rotation of each component are kept.
"""

import traceback
import vanilla
from GlyphsApp import Glyphs, Message

PREFIX = "com.reahayek.replaceBaseGlyphInLigatures"
Glyphs.registerDefaults({
	PREFIX + ".oldName": "",
	PREFIX + ".newName": "",
})


def selectedGlyphs(font):
	glyphs = []
	for layer in font.selectedLayers or []:
		g = layer.parent
		if g is not None and g not in glyphs:
			glyphs.append(g)
	return glyphs


def componentNamesIn(glyphs):
	"""Component names used in the glyphs, most used first."""
	counts = {}
	for g in glyphs:
		names = set()
		for layer in g.layers:
			for comp in layer.components:
				names.add(comp.componentName)
		for n in names:
			counts[n] = counts.get(n, 0) + 1
	return sorted(counts, key=lambda n: (-counts[n], n))


class ReplaceBaseGlyphInLigatures(object):

	def __init__(self):
		font = Glyphs.font
		glyphs = selectedGlyphs(font)
		usedNames = componentNamesIn(glyphs)
		allNames = [g.name for g in font.glyphs]

		self.w = vanilla.FloatingWindow((320, 150), "Replace Base Glyph in Ligatures")
		self.w.oldLabel = vanilla.TextBox((15, 14, 90, 17), "Replace:", sizeStyle="small")
		self.w.oldName = vanilla.ComboBox((100, 12, -15, 21), usedNames, completes=True, sizeStyle="small")
		self.w.newLabel = vanilla.TextBox((15, 44, 90, 17), "With:", sizeStyle="small")
		self.w.newName = vanilla.ComboBox((100, 42, -15, 21), allNames, completes=True, sizeStyle="small")
		self.w.info = vanilla.TextBox((15, 74, -15, 30), "", sizeStyle="small")
		self.w.replaceButton = vanilla.Button((-110, -35, -15, 20), "Replace", sizeStyle="small", callback=self.Main)
		self.w.setDefaultButton(self.w.replaceButton)

		self.LoadPreferences(usedNames)
		self.w.info.set("%d glyph(s) selected." % len(glyphs))
		self.w.open()
		self.w.makeKey()

	def LoadPreferences(self, usedNames):
		oldName = Glyphs.defaults[PREFIX + ".oldName"] or ""
		# prefer the remembered name if it is in the selection, else the most used
		if oldName not in usedNames:
			oldName = usedNames[0] if usedNames else ""
		self.w.oldName.set(oldName)
		self.w.newName.set(Glyphs.defaults[PREFIX + ".newName"] or "")

	def SavePreferences(self, sender=None):
		try:
			Glyphs.defaults[PREFIX + ".oldName"] = self.w.oldName.get().strip()
			Glyphs.defaults[PREFIX + ".newName"] = self.w.newName.get().strip()
			return True
		except Exception:
			print(traceback.format_exc())
			return False

	def Main(self, sender):
		try:
			Glyphs.clearLog()
			self.SavePreferences()
			font = Glyphs.font
			if font is None:
				Message("Replace Base Glyph", "Please open a font first.", OKButton="OK")
				return

			oldName = self.w.oldName.get().strip()
			newName = self.w.newName.get().strip()
			glyphs = selectedGlyphs(font)

			if not glyphs:
				Message("Replace Base Glyph", "Select the ligatures you want to change first.", OKButton="OK")
				return
			if not oldName or not newName:
				Message("Replace Base Glyph", "Please fill in both glyph names.", OKButton="OK")
				return
			if oldName == newName:
				Message("Replace Base Glyph", "Both names are the same, nothing to replace.", OKButton="OK")
				return
			if font.glyphs[newName] is None:
				Message("Replace Base Glyph", "There is no glyph called '%s' in this font." % newName, OKButton="OK")
				return

			print("Replace Base Glyph in Ligatures")
			print("'%s'  ->  '%s' in %d selected glyph(s)\n" % (oldName, newName, len(glyphs)))

			changedGlyphs, totalComps, skipped = 0, 0, []
			font.disableUpdateInterface()
			try:
				for g in glyphs:
					if g.name == newName:
						skipped.append(g.name + " (is the new glyph itself)")
						continue
					count = 0
					g.beginUndo()
					try:
						for layer in g.layers:
							for comp in layer.components:
								if comp.componentName == oldName:
									comp.componentName = newName
									count += 1
					finally:
						g.endUndo()
					if count:
						changedGlyphs += 1
						totalComps += count
						print("  %s: %d component(s) on all layers" % (g.name, count))
					else:
						skipped.append(g.name + " (no '%s' component)" % oldName)
			finally:
				font.enableUpdateInterface()

			if skipped:
				print("\nSkipped:")
				for s in skipped:
					print("  " + s)
			summary = "Changed %d glyph(s), %d component(s)." % (changedGlyphs, totalComps)
			if skipped:
				summary += " Skipped %d (see Macro Window)." % len(skipped)
			print("\n" + summary)
			self.w.info.set(summary)
			Glyphs.redraw()
		except Exception:
			Glyphs.showMacroWindow()
			print("Replace Base Glyph error:\n")
			print(traceback.format_exc())


try:
	if Glyphs.font is None:
		Message("Replace Base Glyph", "Please open a font first.", OKButton="OK")
	else:
		ReplaceBaseGlyphInLigatures()
except Exception:
	Glyphs.showMacroWindow()
	print("Replace Base Glyph error:\n")
	print(traceback.format_exc())
