#MenuTitle: Stem Thickness Analyzer
# -*- coding: utf-8 -*-
__doc__ = """
Measures vertical and horizontal stem thicknesses in selected glyphs
(or all glyphs) by raycasting. Results are grouped by thickness value;
glyphs with multiple distinct stem sizes appear once per size.
Lets you open all glyphs that have a specific stem thickness.
"""

import vanilla
from GlyphsApp import *
from AppKit import NSPoint

NUM_SAMPLES = 40    # scanlines cast per glyph per axis
MIN_STEM    = 5     # thinner values are noise / ignored
MAX_STEM    = 800   # wider values are counters / ignored


# ── Measurement ──────────────────────────────────────────────────────────────

def _intersectionCoords(layer, p1, p2):
	"""
	Returns sorted list of coordinates (x for horizontal scan, y for vertical)
	where the scanline [p1→p2] crosses the layer outlines.
	Handles both NSPoint return values and dict-style return values.
	"""
	try:
		hits = layer.intersectionsBetweenPoints(p1, p2)
	except Exception:
		return []
	if not hits:
		return []

	horizontal = (p1.y == p2.y)
	coords = []
	for h in hits:
		try:
			coords.append(h.x if horizontal else h.y)
		except AttributeError:
			try:
				pt = h.get('point') or h.objectForKey_('point')
				if pt:
					coords.append(pt.x if horizontal else pt.y)
			except Exception:
				pass
	return sorted(coords)


def _stemSet(layer, axis):
	"""
	axis='v': cast horizontal rays → measure width of vertical strokes.
	axis='h': cast vertical rays   → measure height of horizontal strokes.
	Returns a set of integer thickness values found in this layer.
	"""
	bounds = layer.bounds
	bw = bounds.size.width
	bh = bounds.size.height
	if bw < 1 or bh < 1:
		return set()

	ox, oy = bounds.origin.x, bounds.origin.y
	results = set()

	if axis == 'v':
		# horizontal scanlines at evenly-spaced Y positions
		for i in range(NUM_SAMPLES):
			y    = oy + bh * (i + 0.5) / NUM_SAMPLES
			hits = _intersectionCoords(layer,
			                           NSPoint(ox - 5, y),
			                           NSPoint(ox + bw + 5, y))
			for j in range(0, len(hits) - 1, 2):
				t = int(round(hits[j + 1] - hits[j]))
				if MIN_STEM <= t <= MAX_STEM:
					results.add(t)
	else:
		# vertical scanlines at evenly-spaced X positions
		for i in range(NUM_SAMPLES):
			x    = ox + bw * (i + 0.5) / NUM_SAMPLES
			hits = _intersectionCoords(layer,
			                           NSPoint(x, oy - 5),
			                           NSPoint(x, oy + bh + 5))
			for j in range(0, len(hits) - 1, 2):
				t = int(round(hits[j + 1] - hits[j]))
				if MIN_STEM <= t <= MAX_STEM:
					results.add(t)

	return results


def _workLayer(layer):
	"""Return a layer suitable for measurement (decompose if needed)."""
	if layer.components:
		try:
			return layer.copyDecomposedLayer()
		except Exception:
			pass
	return layer


def analyze(font, glyphs):
	"""
	Scan every glyph and return two dicts:
	  vData / hData:  {thickness_int: [glyphName, ...]}
	A glyph appears in multiple groups when it has multiple distinct stem sizes.
	"""
	masterID = font.selectedFontMaster.id
	vData, hData = {}, {}

	for glyph in glyphs:
		layer = glyph.layers[masterID]
		if not layer:
			continue
		if not layer.paths and not layer.components:
			continue

		wl = _workLayer(layer)

		for t in _stemSet(wl, 'v'):
			vData.setdefault(t, []).append(glyph.name)
		for t in _stemSet(wl, 'h'):
			hData.setdefault(t, []).append(glyph.name)

	return vData, hData


# ── Formatting ───────────────────────────────────────────────────────────────

def formatResults(data):
	"""
	Returns a string grouped by thickness value (ascending).
	Each line: glyphName: thickness
	A glyph with two different stems appears on two separate lines.
	"""
	if not data:
		return "(none)"
	lines = []
	for t in sorted(data.keys()):
		for name in sorted(set(data[t])):
			lines.append("%s: %d" % (name, t))
	return "\n".join(lines)


# ── UI ───────────────────────────────────────────────────────────────────────

class StemAnalyzer:
	def __init__(self):
		self._vData = {}
		self._hData = {}

		self.w = vanilla.FloatingWindow(
			(660, 530), "Stem Thickness Analyzer",
			minSize=(520, 400),
		)
		w = self.w

		# ── top bar ──────────────────────────────────────────────────────
		w.btnSelected = vanilla.Button(
			(15, 12, 150, 22), "Analyze Selected",
			callback=self.onAnalyzeSelected,
		)
		w.btnAll = vanilla.Button(
			(175, 12, 120, 22), "Analyze All",
			callback=self.onAnalyzeAll,
		)
		w.masterLabel = vanilla.TextBox(
			(310, 15, -15, 17), "", sizeStyle="small",
		)

		# ── column headers ───────────────────────────────────────────────
		w.vHeader = vanilla.TextBox(
			(15, 44, 300, 17), "Vertical stems  (width of upright strokes)",
			sizeStyle="small",
		)
		w.hHeader = vanilla.TextBox(
			(335, 44, -15, 17), "Horizontal stems  (height of crossbars etc.)",
			sizeStyle="small",
		)

		# ── result panels ─────────────────────────────────────────────────
		w.vResults = vanilla.TextEditor(
			(15, 65, 305, -145), "(run analysis first)",
			readOnly=True,
		)
		w.hResults = vanilla.TextEditor(
			(335, 65, -15, -145), "(run analysis first)",
			readOnly=True,
		)

		# ── divider ───────────────────────────────────────────────────────
		w.divider = vanilla.HorizontalLine((15, -140, -15, 1))

		# ── fetch vertical ────────────────────────────────────────────────
		w.vFetchLabel = vanilla.TextBox(
			(15, -128, 175, 17),
			"Open glyphs — vertical stem =", sizeStyle="small",
		)
		w.vFetchValue = vanilla.EditText(
			(196, -131, 65, 22), "", sizeStyle="small",
		)
		w.vFetchBtn = vanilla.Button(
			(270, -131, 70, 22), "Open",
			callback=self.onOpenVertical,
		)

		# ── fetch horizontal ──────────────────────────────────────────────
		w.hFetchLabel = vanilla.TextBox(
			(15, -98, 175, 17),
			"Open glyphs — horizontal stem =", sizeStyle="small",
		)
		w.hFetchValue = vanilla.EditText(
			(196, -101, 65, 22), "", sizeStyle="small",
		)
		w.hFetchBtn = vanilla.Button(
			(270, -101, 70, 22), "Open",
			callback=self.onOpenHorizontal,
		)

		# ── status ────────────────────────────────────────────────────────
		w.status = vanilla.TextBox(
			(15, -65, -15, 50), "", sizeStyle="small",
		)

		w.open()
		w.makeKey()

	# ── helpers ──────────────────────────────────────────────────────────────

	def _font(self):
		font = Glyphs.font
		if not font:
			self.w.status.set("No font open.")
		return font

	def _run(self, glyphs):
		font = self._font()
		if not font:
			return
		self.w.masterLabel.set("Master: %s" % font.selectedFontMaster.name)
		self.w.status.set("Analyzing %d glyph(s) — please wait…" % len(glyphs))
		self._vData, self._hData = analyze(font, glyphs)
		self.w.vResults.set(formatResults(self._vData))
		self.w.hResults.set(formatResults(self._hData))
		self.w.status.set(
			"Done.  %d distinct vertical value(s), %d distinct horizontal value(s)."
			% (len(self._vData), len(self._hData))
		)

	def _openByValue(self, data, rawValue, label):
		font = self._font()
		if not font:
			return
		try:
			val = int(rawValue.strip())
		except ValueError:
			self.w.status.set("Enter a whole number.")
			return
		names = list(dict.fromkeys(data.get(val, [])))  # preserve order, deduplicate
		if not names:
			self.w.status.set("No glyphs found with %s stem = %d." % (label, val))
			return
		font.newTab(" ".join("/" + n for n in names))
		self.w.status.set(
			"Opened %d glyph(s) with %s stem = %d." % (len(names), label, val)
		)

	# ── callbacks ─────────────────────────────────────────────────────────────

	def onAnalyzeSelected(self, sender):
		font = self._font()
		if not font:
			return
		glyphs = list({l.parent for l in (font.selectedLayers or []) if l.parent})
		if not glyphs:
			self.w.status.set("No glyphs selected — select some and try again.")
			return
		self._run(glyphs)

	def onAnalyzeAll(self, sender):
		font = self._font()
		if not font:
			return
		self._run(list(font.glyphs))

	def onOpenVertical(self, sender):
		self._openByValue(self._vData, self.w.vFetchValue.get(), "vertical")

	def onOpenHorizontal(self, sender):
		self._openByValue(self._hData, self.w.hFetchValue.get(), "horizontal")


StemAnalyzer()
