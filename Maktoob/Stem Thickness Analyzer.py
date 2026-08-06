#MenuTitle: Stem Thickness Analyzer
# -*- coding: utf-8 -*-
__doc__ = """
Measures vertical and horizontal stem thicknesses from actual node positions.

Vertical stems:   nodes sharing the same Y coordinate → horizontal distance
                  between them = vertical stem width.
Horizontal stems: nodes sharing the same X coordinate → vertical distance
                  between them = horizontal stem height.

Groups results by thickness value. A glyph with two distinct vertical stem
thicknesses appears in both groups.
"""

import vanilla
from GlyphsApp import *

MIN_STEM   = 5    # ignore thinner than this (noise)
MAX_STEM   = 600  # ignore wider than this (likely a counter or advance width)
Y_SNAP     = 1    # units: nodes within this Y-distance are considered same level
X_SNAP     = 1    # units: nodes within this X-distance are considered same column


# ── Node collection ───────────────────────────────────────────────────────────

def _oncurvePoints(layer):
	"""
	Return list of (x, y) for every on-curve node in the layer.
	Decomposes components so their nodes are included.
	"""
	src = layer
	if layer.components:
		try:
			src = layer.copyDecomposedLayer()
		except Exception:
			pass
	pts = []
	for path in src.paths:
		for node in path.nodes:
			if node.type != OFFCURVE:
				pts.append((node.x, node.y))
	return pts


# ── Stem measurement ──────────────────────────────────────────────────────────

def _groupByCoord(values, snap):
	"""
	Cluster a list of floats into groups where consecutive values
	are within `snap` units of each other.
	Returns list of lists (each inner list is one cluster).
	"""
	if not values:
		return []
	sv = sorted(values)
	groups = [[sv[0]]]
	for v in sv[1:]:
		if v - groups[-1][-1] <= snap:
			groups[-1].append(v)
		else:
			groups.append([v])
	return groups


def verticalStemThicknesses(layer):
	"""
	Nodes at the same Y level sit on opposite sides of a vertical stroke.
	Returns a set of integer horizontal distances (= vertical stem widths).
	"""
	pts = _oncurvePoints(layer)
	if not pts:
		return set()

	# Group by Y coordinate
	byY = {}
	for x, y in pts:
		key = int(round(y / Y_SNAP)) * Y_SNAP
		byY.setdefault(key, []).append(x)

	stems = set()
	for xs in byY.values():
		if len(xs) < 2:
			continue
		xs_sorted = sorted(xs)
		# Pair up consecutive values: (xs[0],xs[1]), (xs[2],xs[3]), …
		# This follows the winding-rule alternation of filled / unfilled regions.
		for i in range(0, len(xs_sorted) - 1, 2):
			d = int(round(xs_sorted[i + 1] - xs_sorted[i]))
			if MIN_STEM <= d <= MAX_STEM:
				stems.add(d)
	return stems


def horizontalStemThicknesses(layer):
	"""
	Nodes at the same X coordinate sit on opposite sides of a horizontal stroke.
	Returns a set of integer vertical distances (= horizontal stem heights).
	"""
	pts = _oncurvePoints(layer)
	if not pts:
		return set()

	byX = {}
	for x, y in pts:
		key = int(round(x / X_SNAP)) * X_SNAP
		byX.setdefault(key, []).append(y)

	stems = set()
	for ys in byX.values():
		if len(ys) < 2:
			continue
		ys_sorted = sorted(ys)
		for i in range(0, len(ys_sorted) - 1, 2):
			d = int(round(ys_sorted[i + 1] - ys_sorted[i]))
			if MIN_STEM <= d <= MAX_STEM:
				stems.add(d)
	return stems


# ── Analysis ──────────────────────────────────────────────────────────────────

def analyze(font, glyphs):
	"""
	Returns:
	  vData  {thickness: [glyphName, …]}  — vertical stems
	  hData  {thickness: [glyphName, …]}  — horizontal stems
	"""
	masterID = font.selectedFontMaster.id
	vData, hData = {}, {}

	for glyph in glyphs:
		layer = glyph.layers[masterID]
		if not layer or (not layer.paths and not layer.components):
			continue
		for t in verticalStemThicknesses(layer):
			vData.setdefault(t, []).append(glyph.name)
		for t in horizontalStemThicknesses(layer):
			hData.setdefault(t, []).append(glyph.name)

	return vData, hData


def formatResults(data):
	"""
	One line per (glyph, thickness) entry, sorted by thickness.
	A glyph with two distinct stem sizes appears on two separate lines.

	  ainDotless-ar: 35
	  behDotless-ar: 35
	  behDotless-ar: 45
	  meem-ar: 45
	"""
	if not data:
		return "(none)"
	lines = []
	for t in sorted(data.keys()):
		for name in sorted(set(data[t])):
			lines.append("%s: %d" % (name, t))
	return "\n".join(lines)


# ── UI ────────────────────────────────────────────────────────────────────────

class StemAnalyzer:
	def __init__(self):
		self._vData = {}
		self._hData = {}

		self.w = vanilla.FloatingWindow(
			(660, 530), "Stem Thickness Analyzer",
			minSize=(520, 400),
		)
		w = self.w

		# ── top controls ─────────────────────────────────────────────────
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
			(15, 44, 300, 17),
			"Vertical stems  (nodes at same Y → X distance)",
			sizeStyle="small",
		)
		w.hHeader = vanilla.TextBox(
			(335, 44, -15, 17),
			"Horizontal stems  (nodes at same X → Y distance)",
			sizeStyle="small",
		)

		# ── result panels ─────────────────────────────────────────────────
		w.vResults = vanilla.TextEditor(
			(15, 65, 305, -145),
			"(run analysis first)",
			readOnly=True,
		)
		w.hResults = vanilla.TextEditor(
			(335, 65, -15, -145),
			"(run analysis first)",
			readOnly=True,
		)

		# ── divider ───────────────────────────────────────────────────────
		w.divider = vanilla.HorizontalLine((15, -140, -15, 1))

		# ── fetch by vertical value ───────────────────────────────────────
		w.vFetchLabel = vanilla.TextBox(
			(15, -128, 178, 17),
			"Open glyphs — vertical stem =",
			sizeStyle="small",
		)
		w.vFetchValue = vanilla.EditText(
			(200, -131, 60, 22), "", sizeStyle="small",
		)
		w.vFetchBtn = vanilla.Button(
			(270, -131, 70, 22), "Open",
			callback=self.onOpenVertical,
		)

		# ── fetch by horizontal value ─────────────────────────────────────
		w.hFetchLabel = vanilla.TextBox(
			(15, -98, 178, 17),
			"Open glyphs — horizontal stem =",
			sizeStyle="small",
		)
		w.hFetchValue = vanilla.EditText(
			(200, -101, 60, 22), "", sizeStyle="small",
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
		self.w.status.set("Analyzing %d glyph(s)…" % len(glyphs))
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
		names = list(dict.fromkeys(data.get(val, [])))
		if not names:
			self.w.status.set(
				"No glyphs found with %s stem = %d." % (label, val)
			)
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
			self.w.status.set("No glyphs selected.")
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
