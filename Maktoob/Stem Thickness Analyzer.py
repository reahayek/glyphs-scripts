#MenuTitle: Stem Thickness Analyzer
# -*- coding: utf-8 -*-
__doc__ = """
Measures stem thicknesses from on-curve node geometry.

Vertical stem thickness:
  - Smooth on-curve nodes whose two handles share the same X value
    (curved vertical edge / extremum point)
  - Consecutive on-curve nodes with no handle between them sharing X
    (straight vertical edge)
  For each detected edge position, the X distance to the nearest other
  detected edge position = the vertical stem width.

Horizontal stem thickness:
  Same logic with Y values.

Only glyphs with their own outline paths are analyzed; component-only
glyphs are skipped.
"""

import vanilla
from AppKit import NSMakeRect
from GlyphsApp import *

MIN_STEM    = 5
MAX_STEM    = 600
HANDLE_SNAP = 1

_MARGIN    = 15
_GAP       = 10
_HEADER_Y  = 44
_RESULTS_Y = 65
_BOTTOM_H  = 85   # space reserved below results for fetch row + status


# ── Node detection ────────────────────────────────────────────────────────────

def _decomposed(layer):
	if layer.components:
		try:
			return layer.copyDecomposedLayer()
		except Exception:
			pass
	return layer


def _tangentNodes(layer, axis):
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
			if prev_n.type != OFFCURVE or next_n.type != OFFCURVE:
				continue
			pv = (prev_n.x, prev_n.y)[axis]
			nv = (next_n.x, next_n.y)[axis]
			if abs(pv - nv) <= HANDLE_SNAP:
				pts.append((node.x, node.y))
	return pts


def _straightSegmentNodes(layer, axis):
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
			av = (node.x, node.y)[axis]
			bv = (next_n.x, next_n.y)[axis]
			if abs(av - bv) <= HANDLE_SNAP:
				pts.append(((node.x + next_n.x) / 2.0, (node.y + next_n.y) / 2.0))
	return pts


# ── Distance measurement ──────────────────────────────────────────────────────

def _nearestNeighborDistances(pts, coord_idx):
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
	pts = _tangentNodes(layer, axis=0) + _straightSegmentNodes(layer, axis=0)
	return _nearestNeighborDistances(pts, coord_idx=0)


def horizontalStemThicknesses(layer):
	pts = _tangentNodes(layer, axis=1) + _straightSegmentNodes(layer, axis=1)
	return _nearestNeighborDistances(pts, coord_idx=1)


# ── Analysis ──────────────────────────────────────────────────────────────────

def analyze(font, glyphs):
	masterID = font.selectedFontMaster.id
	vData, hData = {}, {}
	for glyph in glyphs:
		layer = glyph.layers[masterID]
		if not layer or not layer.paths:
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
			minSize=(480, 320),
		)
		w = self.w

		# Fixed top controls (vanilla handles these fine)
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

		# Responsive elements — given placeholder rects, positioned by _layout()
		w.vHeader  = vanilla.TextBox((0, 0, 10, 10),
			"Vertical stems  (handles same X → X distance)", sizeStyle="small")
		w.hHeader  = vanilla.TextBox((0, 0, 10, 10),
			"Horizontal stems  (handles same Y → Y distance)", sizeStyle="small")
		w.vResults = vanilla.TextEditor((0, 0, 10, 10),
			"(run analysis first)", readOnly=True)
		w.hResults = vanilla.TextEditor((0, 0, 10, 10),
			"(run analysis first)", readOnly=True)
		w.divider  = vanilla.HorizontalLine((0, 0, 10, 1))

		w.vFetchLabel = vanilla.TextBox((0, 0, 10, 10),
			"Open glyphs — vertical stem =", sizeStyle="small")
		w.vFetchValue = vanilla.EditText((0, 0, 55, 22), "", sizeStyle="small")
		w.vFetchBtn   = vanilla.Button((0, 0, 55, 22), "Open",
			callback=self.onOpenVertical)

		w.hFetchLabel = vanilla.TextBox((0, 0, 10, 10),
			"Open glyphs — horizontal stem =", sizeStyle="small")
		w.hFetchValue = vanilla.EditText((0, 0, 55, 22), "", sizeStyle="small")
		w.hFetchBtn   = vanilla.Button((0, 0, 55, 22), "Open",
			callback=self.onOpenHorizontal)

		w.status = vanilla.TextBox((0, 0, 10, 10), "", sizeStyle="small")

		# Disable autoresizing on all responsive views so our manual
		# setFrame_ calls are not overridden by AppKit on window resize.
		for attr in ("vHeader", "hHeader", "vResults", "hResults", "divider",
		             "vFetchLabel", "vFetchValue", "vFetchBtn",
		             "hFetchLabel", "hFetchValue", "hFetchBtn", "status"):
			getattr(w, attr)._nsObject.setAutoresizingMask_(0)

		w.bind("resize", self._layout)
		self._layout(None)

		w.open()
		w.makeKey()

	# ── layout ───────────────────────────────────────────────────────────────

	def _layout(self, sender):
		cv   = self.w.getNSWindow().contentView()
		winW = cv.frame().size.width
		winH = cv.frame().size.height

		col  = max(80, int((winW - 2 * _MARGIN - _GAP) / 2))
		rx   = _MARGIN + col + _GAP
		resH = max(40, int(winH - _RESULTS_Y - _BOTTOM_H))

		divY_top    = _RESULTS_Y + resH + 5
		fetchY_top  = divY_top + 9
		statusY_top = fetchY_top + 30

		def r(x, y_top, w, h):
			"""Convert vanilla top-origin rect to AppKit bottom-origin NSRect."""
			return NSMakeRect(x, winH - y_top - h, w, h)

		w = self.w
		w.vHeader._nsObject.setFrame_(r(_MARGIN, _HEADER_Y, col, 17))
		w.hHeader._nsObject.setFrame_(r(rx, _HEADER_Y, col, 17))
		w.vResults._nsObject.setFrame_(r(_MARGIN, _RESULTS_Y, col, resH))
		w.hResults._nsObject.setFrame_(r(rx, _RESULTS_Y, col, resH))
		w.divider._nsObject.setFrame_(r(_MARGIN, divY_top, winW - 2 * _MARGIN, 1))

		lbl, val, btn, gap3 = 160, 55, 55, 3

		w.vFetchLabel._nsObject.setFrame_(r(_MARGIN, fetchY_top, lbl, 17))
		w.vFetchValue._nsObject.setFrame_(r(_MARGIN + lbl + gap3, fetchY_top - 3, val, 22))
		w.vFetchBtn._nsObject.setFrame_(r(_MARGIN + lbl + gap3 + val + 5, fetchY_top - 3, btn, 22))

		w.hFetchLabel._nsObject.setFrame_(r(rx, fetchY_top, lbl, 17))
		w.hFetchValue._nsObject.setFrame_(r(rx + lbl + gap3, fetchY_top - 3, val, 22))
		w.hFetchBtn._nsObject.setFrame_(r(rx + lbl + gap3 + val + 5, fetchY_top - 3, btn, 22))

		w.status._nsObject.setFrame_(r(_MARGIN, statusY_top, winW - 2 * _MARGIN, 30))

		cv.setNeedsDisplay_(True)

	# ── helpers ───────────────────────────────────────────────────────────────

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
