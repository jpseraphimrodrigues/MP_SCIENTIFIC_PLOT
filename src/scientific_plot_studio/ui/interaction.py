"""Mouse on the preview: select the unambiguous layer or panel; drag legend and annotations."""

import numpy as np

MINIMUM_DRAG = 4  # pixels


class CanvasInteraction:
    def __init__(self, window):
        self._window = window
        self._press: tuple | None = None  # (position, dragged artist or None)
        canvas = window.preview.canvas
        canvas.mpl_connect("button_press_event", self._on_press)
        canvas.mpl_connect("button_release_event", self._on_release)

    def _on_press(self, event) -> None:
        self._press = None
        if event.button != 1 or self._window.navigation.mode:  # zoom/pan own the mouse
            return
        self._press = (np.array([event.x, event.y]), self._draggable_at(event))

    def _on_release(self, event) -> None:
        if self._press is None:
            return
        (start, artist), self._press = self._press, None
        delta = np.array([event.x, event.y]) - start
        if np.abs(delta).max() < MINIMUM_DRAG:
            self._select(event)
        elif artist is not None:
            self._move(artist, delta)

    def _axes(self):
        return self._window.preview.figure.axes

    def _draggable_at(self, event):
        for ax in self._axes():
            legend = ax.get_legend()
            if legend is not None and legend.contains(event)[0]:
                return legend
        for ax in self._axes():
            for text in ax.texts:
                if text.get_gid() and text.get_window_extent().contains(event.x, event.y):
                    return text
        return None

    def _select(self, event) -> None:
        found: set[str] = set()
        for ax in self._axes():
            for artist in [*ax.lines, *ax.collections, *ax.patches, *ax.texts]:
                gid = artist.get_gid()
                if gid and "/" in gid and artist.contains(event)[0]:
                    found.add(gid)
        if len(found) == 1:  # overlapping layers: do not guess
            panel_id, layer_id = found.pop().split("/", 1)
            self._window.select_by_id(panel_id, layer_id)
        elif event.inaxes is not None and event.inaxes.get_gid():
            self._window.select_by_id(event.inaxes.get_gid())

    def _move(self, artist, delta) -> None:
        gid = artist.get_gid() or ""
        panel_id, _, name = gid.partition("/")
        panel = next((p for p in self._window.project.figure.panels if p.id == panel_id), None)
        if panel is None:  # the global legend is positioned by its own option
            return
        axes = artist.axes if artist.axes is not None else self._axes()[0]
        if name == "legend":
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
        self._window.mark_changed(commit=True)
