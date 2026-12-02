# MenuTitle: Refresh Linked Metrics
# -*- coding: utf-8 -*-
from __future__ import division, print_function, unicode_literals

__doc__ = """
One click, no window: refreshes every out-of-date (red) metrics key in the
whole frontmost font — all masters plus brace & bracket layers — like pressing
the refresh button on each glyph. Works from Edit view, Font view or Font Info.
Runs repeated passes so chains settle (n -> m -> m.sc). Old backup layers are
left alone. Shortcut: Cmd+Ctrl+Shift+R (set in Glyphs' shortcut settings).
Each changed glyph gets its own undo step.
"""

import traceback
from GlyphsApp import Glyphs, Message

MAX_PASSES = 10


def isOutOfSync(layer):
	try:
		return bool(layer.metricsKeysOutOfSync())
	except Exception:
		return False


def refreshLinkedMetrics(font):
	layers = [
		layer
		for glyph in font.glyphs
		for layer in glyph.layers
		if layer.isMasterLayer or layer.isSpecialLayer
	]

	updated = set()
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
				updated.add(glyph.name)

	stillRed = [l for l in layers if isOutOfSync(l)]
	return updated, stillRed


def main():
	font = Glyphs.font
	if font is None:
		Message("Refresh Linked Metrics", "No font is open.", OKButton="OK")
		return

	Glyphs.clearLog()
	print("Refresh Linked Metrics — %s\n" % font.familyName)

	font.disableUpdateInterface()
	try:
		updated, stillRed = refreshLinkedMetrics(font)
	except Exception:
		Glyphs.showMacroWindow()
		print("❌ Error:\n%s" % traceback.format_exc())
		return
	finally:
		font.enableUpdateInterface()

	if updated:
		print("✅ Updated %i glyphs: %s" % (len(updated), " ".join(sorted(updated))))
	else:
		print("Everything was already up to date.")

	if stillRed:
		print("\n⚠️ %i layers still red (missing glyph, typo, or a loop in the keys):" % len(stillRed))
		for l in stillRed:
			g = l.parent
			print("   %s / %s   L=%s  R=%s  W=%s" % (
				g.name, l.name,
				l.leftMetricsKey or g.leftMetricsKey,
				l.rightMetricsKey or g.rightMetricsKey,
				l.widthMetricsKey or g.widthMetricsKey))

	message = "%i glyphs updated" % len(updated) if updated else "Already up to date"
	if stillRed:
		message += " · %i still red (see Macro Window)" % len(stillRed)
	Glyphs.showNotification("Refresh Linked Metrics", message)


main()
