"""Mouse on the preview: select and annotate points; drag legend, annotations and zoom boxes."""

import numpy as np
from matplotlib.axes import Axes

from ..data.filters import filter_mask
from ..models import DATA_KINDS

MINIMUM_DRAG = 4  # pixels


class CanvasInteraction:
    def __init__(self, window):
        self._window = window
        self._press: tuple | None = None  # (position, dragged artist or None, double click)
        self._last: tuple | None = None  # (position, gid chosen): clicking again goes deeper
        canvas = window.preview.canvas
        canvas.mpl_connect("button_press_event", self._on_press)
        canvas.mpl_connect("button_release_event", self._on_release)
        canvas.mpl_connect("motion_notify_event", self._on_motion)

    def _on_press(self, event) -> None:
        self._press = None
        if event.button != 1 or self._window.navigation.mode:  # zoom/pan own the mouse
            return
        self._press = (np.array([event.x, event.y]), self._draggable_at(event), event.dblclick)

    def _on_motion(self, event) -> None:
        if self._press is None or self._press[1] is None:
            return
        start, artist, _ = self._press
        delta = np.array([event.x, event.y]) - start
        if np.abs(delta).max() < MINIMUM_DRAG:
            return
        box = artist.get_window_extent()
        corner = box.p0 + self._inside(box, delta)
        self._window.preview.show_outline(*corner, box.width, box.height)

    def _inside(self, box, delta):
        """The part of a drag that keeps the item within the figure."""
        figure = self._window.preview.figure.bbox
        low, high = figure.p0 - box.p0, figure.p1 - box.p1
        return np.clip(delta, np.minimum(low, 0), np.maximum(high, 0))

    def _on_release(self, event) -> None:
        self._window.preview.outline.hide()
        if event.button == 3 and not self._window.navigation.mode:
            self._offer_annotation(event)
            return
        if self._press is None:
            return
        (start, artist, double), self._press = self._press, None
        delta = np.array([event.x, event.y]) - start
        if np.abs(delta).max() >= MINIMUM_DRAG:
            if artist is not None:
                self._move(artist, self._inside(artist.get_window_extent(), delta))
        elif self._on_legend(event):
            if double:
                self._open_legend(event)
        else:
            self._select(event)

    def _axes(self):
        return self._window.preview.figure.axes

    def _legends(self):
        figure = self._window.preview.figure
        own = [ax.get_legend() for ax in figure.axes if ax.get_legend() is not None]
        return own + list(figure.legends)

    def _on_legend(self, event) -> bool:
        return any(legend.contains(event)[0] for legend in self._legends())

    def _open_legend(self, event) -> None:
        for legend in self._legends():
            panel_id = (legend.get_gid() or "").partition("/")[0]
            if legend.contains(event)[0] and panel_id:
                self._window.select_by_id(panel_id)  # "global" matches no panel
        self._window.show_inspector(3)

    def _draggable_at(self, event):
        for ax in self._axes():
            legend = ax.get_legend()
            if legend is not None and legend.contains(event)[0]:
                return legend
        for inset in self._insets(event):
            return inset
        for ax in self._axes():
            for text in ax.texts:
                if text.get_gid() and text.get_window_extent().contains(event.x, event.y):
                    return text
        return None

    def _insets(self, event) -> list:
        """Zoom boxes under the cursor."""
        return [
            inset
            for ax in self._axes()
            for inset in ax.child_axes
            if inset.get_gid() and inset.get_window_extent().contains(event.x, event.y)
        ]

    def _under(self, event) -> dict:
        """gid -> artist of every layer under the cursor, the one drawn on top first."""
        found = []
        for ax in self._axes():
            for artist in [*ax.lines, *ax.collections, *ax.patches, *ax.texts]:
                gid = artist.get_gid()
                if gid and "/" in gid and artist.contains(event)[0]:
                    found.append((artist.get_zorder(), len(found), gid, artist))
        result: dict = {inset.get_gid(): inset for inset in self._insets(event)}
        for _, _, gid, artist in sorted(found, key=lambda f: f[:2], reverse=True):
            result.setdefault(gid, artist)
        return result

    def _select(self, event) -> None:
        found = self._under(event)
        position = np.array([event.x, event.y])
        if not found:
            self._last = None
            self._window.preview.highlight()
            if event.inaxes is not None and event.inaxes.get_gid():
                self._window.select_by_id(event.inaxes.get_gid())
            return
        gids = list(found)
        index = 0
        if self._last is not None and self._last[1] in gids:
            if np.abs(position - self._last[0]).max() < MINIMUM_DRAG:
                index = (gids.index(self._last[1]) + 1) % len(gids)
        gid = gids[index]
        self._last = (position, gid)
        panel_id, layer_id = gid.split("/", 1)
        self._window.select_by_id(panel_id, layer_id)
        self._window.preview.highlight(gid)
        self._show_in_table(found[gid].axes, layer_id, position)

    def _show_in_table(self, ax, layer_id: str, position) -> None:
        """Select the table row of the point nearest to the click."""
        layer = next((x for x in self._window.panel.layers if x.id == layer_id), None)
        found = None if layer is None else self._nearest(ax, layer, position)
        if found is not None:
            self._window.show_row(layer.source, found[0], layer.y)

    def _nearest(self, ax, layer, position) -> tuple[int, float, float] | None:
        """Table row and plotted X, Y of the data point nearest to a screen position."""
        if layer.kind not in DATA_KINDS:
            return None
        table = self._window.tables.get(layer.source)
        if table is None or not {layer.x, layer.y} <= set(table.columns):
            return None
        try:  # the preview may still show the layer as it was before the last edit
            rows = np.flatnonzero(filter_mask(table, layer.filters))
            x = np.asarray(ax.xaxis.convert_units(table[layer.x].to_numpy()[rows]), dtype=float)
            y = table[layer.y].to_numpy(dtype=float, na_value=np.nan)[rows]
            if layer.kind == "bar" and layer.base_column:
                y = y + table[layer.base_column].to_numpy(dtype=float, na_value=np.nan)[rows]
        except (KeyError, ValueError, TypeError):
            return None
        if not rows.size:
            return None
        delta = np.abs(ax.transData.transform(np.column_stack([x, y])) - position)
        if layer.kind in ("bar", "area"):  # anywhere above the X position counts
            distance = delta[:, 0] + 1e-3 * delta[:, 1]
        else:
            distance = np.hypot(delta[:, 0], delta[:, 1])
        distance = np.where(np.isfinite(distance), distance, np.inf)
        best = int(distance.argmin())
        if not np.isfinite(distance[best]):
            return None
        return int(rows[best]), float(x[best]), float(y[best])

    def _offer_annotation(self, event) -> None:
        position = np.array([event.x, event.y])
        for gid, artist in self._under(event).items():
            panel_id, layer_id = gid.split("/", 1)
            panels = self._window.project.figure.panels
            panel = next((p for p in panels if p.id == panel_id), None)
            layers = [] if panel is None else panel.layers
            layer = next((x for x in layers if x.id == layer_id), None)
            if layer is None or layer.kind not in DATA_KINDS:
                continue
            found = self._nearest(artist.axes, layer, position)
            if found is None:
                continue
            row, x, y = found
            if layer.kind == "bar":  # grouped and stacked bars are not at the data position
                x = artist.get_x() + artist.get_width() / 2
                y = artist.get_y() + artist.get_height()
            if not self._window.ask_point_action(layer.label or layer.y):
                return
            display = artist.axes.transData.transform((x, y))
            fraction = artist.axes.transAxes.inverted().transform(display)
            self._window.select_by_id(panel_id)
            self._window.annotate_point(layer, row, (float(x), float(y)), fraction)
            return
        if event.inaxes is not None and event.inaxes.get_gid() and not self._under(event):
            self._window.ask_axes_action(event.inaxes.get_gid())

    def _move(self, artist, delta) -> None:
        gid = artist.get_gid() or ""
        panel_id, _, name = gid.partition("/")
        panel = next((p for p in self._window.project.figure.panels if p.id == panel_id), None)
        if panel is None:  # the global legend is positioned by its own option
            return
        axes = artist.axes if artist.axes is not None else self._axes()[0]
        if isinstance(artist, Axes):  # zoom box: move it inside its parent
            parent = next(ax for ax in self._axes() if artist in ax.child_axes)
            layer = next((item for item in panel.layers if item.id == name), None)
            if layer is None:
                return
            corner = parent.transAxes.inverted().transform(artist.get_window_extent().p0 + delta)
            layer.box = [*(round(float(np.clip(v, -1, 2)), 4) for v in corner), *layer.box[2:]]
        elif name == "legend":
            corner = artist.get_window_extent().p0 + delta
            anchor = axes.transAxes.inverted().transform(corner)
            panel.legend_location = "custom"
            panel.legend_anchor = [round(float(v), 4) for v in anchor]
        else:
            layer = next((item for item in panel.layers if item.id == name), None)
            if layer is None:
                return
            transform = {
                "axes": axes.transAxes,
                "data": axes.transData,
                "figure": self._window.preview.figure.transFigure,
            }[layer.coords]
            moved = transform.inverted().transform(
                transform.transform((layer.value, layer.value2)) + delta
            )
            layer.value, layer.value2 = (round(float(v), 4) for v in moved)
        self._window.select_by_id(panel_id)
        self._window.show_panel_values()
        if isinstance(artist, Axes):  # keep the position fields up to date
            self._window.select_by_id(panel_id, name)
        self._window.mark_changed(commit=True)
