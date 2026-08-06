#MenuTitle: Stem Thickness Analyzer
# -*- coding: utf-8 -*-
__doc__ = """
Measures stem thicknesses from tangent (smooth) on-curve nodes whose
handles are co-linear with the stroke direction.

Vertical stem thickness:
  Find smooth on-curve nodes where both neighboring handles share the
  same X value (handles point straight up/down → vertical tangent).
  For each such node, measure the X distance to its nearest other
  vertical-tangent node. That distance = the vertical stem width.

Horizontal stem thickness:
  Same, but handles share the same Y value (horizontal tangent) and
  the measured distance is the Y gap to the nearest neighbor.

Groups results by thickness value.
"""

import vanilla
from GlyphsApp import *

MIN_STEM    = 5    # ignore thinner than this (noise)
MAX_STEM    = 600  # ignore wider than this
HANDLE_SNAP = 1    # handles must agree within this many units to count


# ── Node detection ────────────────────────────────────────────────────────────

def _decomposed(layer):
	if layer.components:
		try:
			return layer.copyDecomposedLayer()
		except Exception:
			pass
	return layer


def _tangentNodes(layer, axis):
	"""
	Return list of (x, y) for every smooth on-curve node whose two
	neighboring handles share the same value on `axis` (0=X, 1=Y).
	"""
	src = _decomposed(layer)
	pts = []
	for path in src.paths:
		nodes = path.nodes
		n = len(nodes)
		for i, node in enumerate(nodes):
			if node.type == OFFCURVE or not node.smooth:
				continue
			prev_n = nodes[(i - 1) % n]
			next_n = nodes[(i + 1) % n]
			# Both neighbors must be handles (off-curve)
			if prev_n.type != OFFCURVE or next_n.type != OFFCURVE:
				continue
			pv = (prev_n.x, prev_n.y)[axis]
			nv = (next_n.x, next_n.y)[axis]
			if abs(pv - nv) <= HANDLE_SNAP:
				pts.append((node.x, node.y))
	return pts


def _straightSegmentNodes(layer, axis):
	"""
	Return list of (x, y) midpoints for every pair of consecutive on-curve
	nodes (no handle between them) that share the same value on `axis`
	(0=X → vertical straight edge, 1=Y → horizontal straight edge).
	The midpoint represents the segment's position for nearest-neighbor lookup.
	"""
	src = _decomposed(layer)
	pts = []
	for path in src.paths:
		nodes = path.nodes
		n = len(nodes)
		for i, node in enumerate(nodes):
			if node.type == OFFCURVE:
				continue
			next_n = nodes[(i + 1) % n]
			if next_n.type == OFFCURVE:
				continue
			# Both are on-curve → straight segment; check shared axis value
			av = (node.x, node.y)[axis]
			bv = (next_n.x, next_n.y)[axis]
			if abs(av - bv) <= HANDLE_SNAP:
				mid_x = (node.x + next_n.x) / 2.0
				mid_y = (node.y + next_n.y) / 2.0
				pts.append((mid_x, mid_y))
	return pts


# ── Distance measurement ──────────────────────────────────────────────────────

def _nearestNeighborDistances(pts, coord_idx):
	"""
	For each point, find its nearest other point (Euclidean distance)
	and record the absolute difference along coord_idx (0=X, 1=Y).
	Returns a set of integer stem thicknesses.
	"""
	stems = set()
	for i, a in enumerate(pts):
		min_dist = float('inf')
		nearest  = None
		for j, b in enumerate(pts):
			if j == i:
				continue
			dist = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
			if dist < min_dist:
				min_dist = dist
				nearest  = b
		if nearest is not None:
			d = int(round(abs(nearest[coord_idx] - a[coord_idx])))
			if MIN_STEM <= d <= MAX_STEM:
				stems.add(d)
	return stems


def verticalStemThicknesses(layer):
	"""
	Collect vertical edge positions from:
	  - smooth on-curve nodes whose handles share the same X (curved edge)
	  - consecutive on-curve nodes with no handle between them sharing X (straight edge)
	Then measure X distance from each to its nearest neighbor.
	"""
	pts = _tangentNodes(layer, axis=0) + _straightSegmentNodes(layer, axis=0)
	return _nearestNeighborDistances(pts, coord_idx=0)


def horizontalStemThicknesses(layer):
	"""
	Collect horizontal edge positions from:
	  - smooth on-curve nodes whose handles share the same Y (curved edge)
	  - consecutive on-curve nodes with no handle between them sharing Y (straight edge)
	Then measure Y distance from each to its nearest neighbor.
	"""
	pts = _tangentNodes(layer, axis=1) + _straightSegmentNodes(layer, axis=1)
	return _nearestNeighborDistances(pts, coord_idx=1)


# ── Analysis ──────────────────────────────────────────────────────────────────

def analyze(font, glyphs):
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

		w.vHeader = vanilla.TextBox(
			(15, 44, 300, 17),
			"Vertical stems  (handles same X → X distance)",
			sizeStyle="small",
		)
		w.hHeader = vanilla.TextBox(
			(335, 44, -15, 17),
			"Horizontal stems  (handles same Y → Y distance)",
			sizeStyle="small",
		)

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

		w.divider = vanilla.HorizontalLine((15, -140, -15, 1))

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

		w.status = vanilla.TextBox(
			(15, -65, -15, 50), "", sizeStyle="small",
		)

		w.open()
		w.makeKey()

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
			self.w.status.set("No glyphs with %s stem = %d." % (label, val))
			return
		font.newTab(" ".join("/" + n for n in names))
		self.w.status.set(
			"Opened %d glyph(s) with %s stem = %d." % (len(names), label, val)
		)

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
