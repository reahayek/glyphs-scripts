# MenuTitle: Refresh Linked Metrics
# -*- coding: utf-8 -*-
from __future__ import division, print_function, unicode_literals

__doc__ = """
Updates every metrics key (linked spacing) that is out of date — the red keys
you would otherwise refresh by hand. Example: if “m” uses “n” for both sides and
you respace the “n”, this refreshes the “m” for you, across the whole font.

Runs several passes so chains get updated too (n → m → m.sc …).
Old backup layers are skipped unless you tick the option.
"""

import traceback
import vanilla
from GlyphsApp import Glyphs, Message

PREFIX = "com.reahayek.refreshLinkedMetrics"
MAX_PASSES = 10


def isOutOfSync(layer):
	try:
		return bool(layer.metricsKeysOutOfSync())
	except Exception:
		return False


def isBackupLayer(layer):
	return not (layer.isMasterLayer or layer.isSpecialLayer)


class RefreshLinkedMetrics(object):

	def __init__(self):
		Glyphs.registerDefaults({
			PREFIX + ".scope": 0,
			PREFIX + ".allMasters": 1,
			PREFIX + ".specialLayers": 1,
			PREFIX + ".backupLayers": 0,
			PREFIX + ".openTab": 1,
		})

		w, h = 330, 200
		self.w = vanilla.FloatingWindow((w, h), "Refresh Linked Metrics", autosaveName=PREFIX + ".mainwindow")

		y = 12
		self.w.scopeText = vanilla.TextBox((15, y + 2, 60, 17), "Glyphs:", sizeStyle="small")
		self.w.scope = vanilla.PopUpButton((70, y, -15, 17), ["Whole font", "Selected glyphs only"], sizeStyle="small", callback=self.SavePreferences)
		y += 26
		self.w.allMasters = vanilla.CheckBox((15, y, -15, 20), "All masters (otherwise current master only)", sizeStyle="small", callback=self.SavePreferences)
		y += 22
		self.w.specialLayers = vanilla.CheckBox((15, y, -15, 20), "Include brace & bracket layers", sizeStyle="small", callback=self.SavePreferences)
		y += 22
		self.w.backupLayers = vanilla.CheckBox((15, y, -15, 20), "Include old backup layers", sizeStyle="small", callback=self.SavePreferences)
		y += 22
		self.w.openTab = vanilla.CheckBox((15, y, -15, 20), "Open a tab with the updated glyphs", sizeStyle="small", callback=self.SavePreferences)
		y += 32

		self.w.runButton = vanilla.Button((-110, -35, -15, -15), "Refresh", sizeStyle="regular", callback=self.Main)
		self.w.setDefaultButton(self.w.runButton)

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	def LoadPreferences(self):
		try:
			self.w.scope.set(Glyphs.defaults[PREFIX + ".scope"])
			self.w.allMasters.set(Glyphs.defaults[PREFIX + ".allMasters"])
			self.w.specialLayers.set(Glyphs.defaults[PREFIX + ".specialLayers"])
			self.w.backupLayers.set(Glyphs.defaults[PREFIX + ".backupLayers"])
			self.w.openTab.set(Glyphs.defaults[PREFIX + ".openTab"])
		except Exception:
			print(traceback.format_exc())

	def SavePreferences(self, sender=None):
		try:
			Glyphs.defaults[PREFIX + ".scope"] = self.w.scope.get()
			Glyphs.defaults[PREFIX + ".allMasters"] = self.w.allMasters.get()
			Glyphs.defaults[PREFIX + ".specialLayers"] = self.w.specialLayers.get()
			Glyphs.defaults[PREFIX + ".backupLayers"] = self.w.backupLayers.get()
			Glyphs.defaults[PREFIX + ".openTab"] = self.w.openTab.get()
			return True
		except Exception:
			print(traceback.format_exc())
			return False

	def layersToCheck(self, font):
		scopeSelected = self.w.scope.get() == 1
		allMasters = bool(self.w.allMasters.get())
		withSpecial = bool(self.w.specialLayers.get())
		withBackups = bool(self.w.backupLayers.get())
		currentMasterId = font.selectedFontMaster.id

		if scopeSelected:
			glyphs = []
			for layer in font.selectedLayers or []:
				g = layer.parent
				if g is not None and g not in glyphs:
					glyphs.append(g)
		else:
			glyphs = list(font.glyphs)

		layers = []
		for glyph in glyphs:
			for layer in glyph.layers:
				if not allMasters and layer.associatedMasterId != currentMasterId:
					continue
				if layer.isMasterLayer:
					layers.append(layer)
				elif layer.isSpecialLayer:
					if withSpecial:
						layers.append(layer)
				elif withBackups:
					layers.append(layer)
		return glyphs, layers

	def Main(self, sender):
		Glyphs.clearLog()
		font = Glyphs.font
		if font is None:
			Message("No font open", "Please open a font first.", OKButton="OK")
			return
		self.SavePreferences()

		glyphs, layers = self.layersToCheck(font)
		if not layers:
			Message("Nothing to do", "No glyphs selected (or no layers match the options).", OKButton="OK")
			return

		print("Refresh Linked Metrics — %s" % font.familyName)
		print("Checking %i layers in %i glyphs…\n" % (len(layers), len(glyphs)))

		updated = {}  # glyph name -> set of layer names
		stillRed = []
		font.disableUpdateInterface()
		try:
			# Several passes so chains (n -> m -> m.sc) settle.
			for passNo in range(1, MAX_PASSES + 1):
				red = [l for l in layers if isOutOfSync(l)]
				if not red:
					break
				print("Pass %i: %i layers out of sync" % (passNo, len(red)))
				for layer in red:
					glyph = layer.parent
					before = (layer.LSB, layer.RSB, layer.width)
					glyph.beginUndo()
					try:
						layer.syncMetrics()
					finally:
						glyph.endUndo()
					if (layer.LSB, layer.RSB, layer.width) != before:
						updated.setdefault(layer.parent.name, set()).add(layer.name)
			stillRed = [l for l in layers if isOutOfSync(l)]
		except Exception:
			Glyphs.showMacroWindow()
			print("\n❌ Error:\n%s" % traceback.format_exc())
		finally:
			font.enableUpdateInterface()

		print()
		if updated:
			print("✅ Updated %i glyphs:" % len(updated))
			for name in sorted(updated):
				print("   %s  (%s)" % (name, ", ".join(sorted(updated[name]))))
		else:
			print("Everything was already up to date.")

		if stillRed:
			print("\n⚠️ %i layers are still red — usually a key pointing to a missing glyph, a typo, or a loop (A uses B, B uses A):" % len(stillRed))
			for l in stillRed:
				g = l.parent
				print("   %s / %s   L=%s  R=%s  W=%s" % (
					g.name, l.name,
					l.leftMetricsKey or g.leftMetricsKey,
					l.rightMetricsKey or g.rightMetricsKey,
					l.widthMetricsKey or g.widthMetricsKey))

		if updated and self.w.openTab.get():
			font.newTab("/" + "/".join(sorted(updated)))

		Glyphs.showMacroWindow()
		Glyphs.showNotification("Refresh Linked Metrics", "%i glyphs updated, %i layers still red." % (len(updated), len(stillRed)))


RefreshLinkedMetrics()
