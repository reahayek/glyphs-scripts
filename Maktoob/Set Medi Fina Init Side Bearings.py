#MenuTitle: Set Medi Fina Init Side Bearings
# -*- coding: utf-8 -*-
__doc__ = """
Sets side bearing metrics keys for .medi, .fina, and .init glyphs:
  .medi — LSB and RSB both linked to behDotless-ar.medi
  .fina — RSB only linked to behDotless-ar.medi
  .init — LSB only linked to behDotless-ar.medi
Applies to any glyph whose name contains "-ar" and .medi, .fina or .init.
The position can be followed by more suffixes (e.g. ligatures named
"beh_noon-ar.fina.rlig" or variants like ".fina.short").
The reference glyph (behDotless-ar.medi) is always skipped.
Works on selected glyphs, or all glyphs if nothing is selected.
Applies across all masters and syncs spacing immediately.
"""

REFERENCE = "behDotless-ar.medi"
METRICS_KEY = REFERENCE

font = Glyphs.font
if not font:
	Glyphs.showMacroWindow()
	print("No font open.")
else:
	if not font.glyphs[REFERENCE]:
		Glyphs.showMacroWindow()
		print("Reference glyph '%s' not found in font." % REFERENCE)
	else:
		# Collect target glyphs from: font view selection, active edit-view
		# glyph, or all glyphs as a fallback — whichever applies.
		seen = set()
		selectedGlyphs = []

		def _add(g):
			if g and g.id not in seen:
				seen.add(g.id)
				selectedGlyphs.append(g)

		for layer in (font.selectedLayers or []):
			if layer.parent:
				_add(layer.parent)

		tab = font.currentTab
		if tab:
			try:
				activeLayer = tab.activeLayer()
				if activeLayer and activeLayer.parent:
					_add(activeLayer.parent)
			except Exception:
				pass

		if not selectedGlyphs:
			selectedGlyphs = list(font.glyphs)

		mediCount = 0
		finaCount = 0
		initCount = 0

		refGlyph = font.glyphs[REFERENCE]

		font.disableUpdateInterface()
		try:
			for glyph in selectedGlyphs:
				name = glyph.name or ""

				if name == REFERENCE:
					continue

				# Look for the position anywhere in the suffixes, not just at
				# the end, so ligatures like "beh_noon-ar.fina.rlig" and
				# variants like "alef-ar.fina.short" are included too.
				# Only Arabic glyphs (name contains "-ar").
				if "-ar" not in name:
					continue
				suffixes = name.split(".")[1:]
				isMedi = "medi" in suffixes
				isFina = "fina" in suffixes
				isInit = "init" in suffixes

				if not isMedi and not isFina and not isInit:
					continue

				glyph.beginUndo()
				try:
					if isMedi:
						glyph.leftMetricsKey  = METRICS_KEY
						glyph.rightMetricsKey = METRICS_KEY
						mediCount += 1
					elif isFina:
						glyph.rightMetricsKey = METRICS_KEY
						finaCount += 1
					elif isInit:
						glyph.leftMetricsKey = METRICS_KEY
						initCount += 1

					# Directly copy spacing values from the reference layer
					# per master so the edit view updates immediately.
					for master in font.masters:
						refLayer = refGlyph.layers[master.id]
						targetLayer = glyph.layers[master.id]
						if not refLayer or not targetLayer:
							continue
						if isMedi:
							targetLayer.LSB = refLayer.LSB
							targetLayer.RSB = refLayer.RSB
						elif isFina:
							targetLayer.RSB = refLayer.RSB
						elif isInit:
							targetLayer.LSB = refLayer.LSB
				finally:
					glyph.endUndo()
		finally:
			font.enableUpdateInterface()

		Glyphs.redraw()

		print("Done.")
		print("  .medi glyphs updated: %d (LSB + RSB → %s)" % (mediCount, REFERENCE))
		print("  .fina glyphs updated: %d (RSB → %s)" % (finaCount, REFERENCE))
		print("  .init glyphs updated: %d (LSB → %s)" % (initCount, REFERENCE))
