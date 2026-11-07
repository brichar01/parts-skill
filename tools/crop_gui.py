"""Display a datasheet page and pick regions to crop.

Drag to select a region, move or resize it, then save it as a vector SVG or a raster PNG.
The page is rendered from the SVG `pdftocairo` writes, through librsvg and cairo, and the
saved crop comes from the same `crop_page_svg` geometry.

Run it with the project environment so GTK, librsvg and pycairo resolve:

    uv run python tools/crop_gui.py parts/THVD1450D --page 12

Without a path it opens a loader that lists the PDFs under `parts/` and can open any other
PDF, and closing the crop window returns to it:

    uv run python tools/crop_gui.py
"""

import argparse
import sys
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402  pylint: disable=wrong-import-position

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crop_selection  # noqa: E402
import crop_writer  # noqa: E402
from pdf_page_view import PageRenderer, resolve_pdf  # noqa: E402

ZOOM_MIN = 0.1
# A full page at 4x is 2448x3168 device pixels, about 31 MB, which keeps the surface cheap.
# Raise this once rendering only the visible viewport is added.
ZOOM_MAX = 4.0
ZOOM_STEP = 1.25
FIT_PADDING = 16
HANDLE_PX = 4
HIT_PX = 7
HINT_MARGIN = 12
BACKGROUND = (0.45, 0.45, 0.45)
# GTK's 500 ms default pops the long canvas and button hints up almost immediately.
TOOLTIP_TIMEOUT_MS = 3000
COLLECTION_ROOT = Path(__file__).resolve().parents[1]
PARTS_DIR = COLLECTION_ROOT / "parts"


def parse_args():
    """Return the parsed command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", type=Path, nargs="?", default=None,
                        help="Part folder or PDF (omit to choose one in a loader)")
    parser.add_argument("--page", type=int, default=1, metavar="N", help="Page to show first")
    return parser.parse_args()


def list_pdfs(root=None):
    """Return the datasheet PDFs under `root`, sorted by part folder."""
    folder = Path(root) if root is not None else PARTS_DIR
    if not folder.is_dir():
        return []
    return sorted(folder.glob("*/*.pdf"))


class CropWindow(Gtk.ApplicationWindow):
    """One datasheet page, scrolled and zoomed, with the page SVG rendered through cairo."""

    def __init__(self, application, pdf, renderer, page, loader=None):
        """Build the window for `pdf` and show `page`."""
        super().__init__(application=application)
        self.pdf = pdf
        self.renderer = renderer
        self.loader = loader
        self.page = min(max(page, 1), renderer.pages)
        self.scale = 1.0
        self.device_scale = self.get_scale_factor()
        self.fit_mode = True
        self.set_default_size(1100, 900)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.surface = None
        self.selection = None
        self._drag = None
        self._cursor_name = None
        self._syncing = False
        self._refit_pending = False
        self._status_timer = 0
        self.png_dpi = 300
        self.out_dir = self.pdf.parent / "figures"
        self._build_ui()
        self.connect("key-press-event", self.on_key)
        self.connect("notify::scale-factor", self.on_scale_factor)
        self.connect("destroy", self.on_destroy)
        self.show_all()
        self.load_page()

    def _build_ui(self):
        """Create the header controls, the scrolling canvas and the status bar."""
        header = Gtk.HeaderBar(show_close_button=True)
        header.set_title(self.pdf.name)
        self.set_titlebar(header)
        self.header = header

        self.prev_button = self._button("◀", "Previous page (Page Up)", self.on_prev)
        self.next_button = self._button("▶", "Next page (Page Down)", self.on_next)
        self.page_spin = Gtk.SpinButton.new_with_range(1, self.renderer.pages, 1)
        self.page_spin.set_numeric(True)
        self.page_spin.set_width_chars(4)
        self.page_spin.set_tooltip_text("Page number")
        self.page_spin.connect("value-changed", self.on_spin)
        self.page_total = Gtk.Label(label=f"/ {self.renderer.pages}")
        self.page_total.set_margin_start(4)
        self.page_total.set_margin_end(8)
        for widget in (self.prev_button, self.page_spin, self.page_total, self.next_button):
            header.pack_start(widget)

        self.fit_button = self._button("Fit", "Fit page to window (0)", self.on_fit)
        self.actual_button = self._button("1:1", "Actual size (1)", self.on_actual)
        self.zoom_out_button = self._button("−", "Zoom out (Ctrl+scroll, −)", self.on_zoom_out)
        self.zoom_in_button = self._button("+", "Zoom in (Ctrl+scroll, +)", self.on_zoom_in)
        self.save_button = self._button("Save…", "Save the selection as SVG or PNG (Enter)",
                                        self.on_save)
        self.save_button.set_sensitive(False)
        self.zoom_label = Gtk.Label(label="100%")
        self.zoom_label.set_width_chars(6)
        for widget in (self.zoom_in_button, self.zoom_label, self.zoom_out_button,
                       self.actual_button, self.fit_button, self.save_button):
            header.pack_end(widget)
        if self.loader is not None:
            self.open_button = self._button("Open…", "Choose another PDF (Ctrl+O)",
                                            self.on_open_other)
            header.pack_end(self.open_button)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(body)

        self.scroller = Gtk.ScrolledWindow()
        self.scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        # Without this, the page surface's size request becomes the window's natural size, the
        # window grows to the page, and fit would chase its own output.
        self.scroller.set_propagate_natural_width(False)
        self.scroller.set_propagate_natural_height(False)
        self.area = Gtk.DrawingArea()
        self.area.set_can_focus(True)
        self.area.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK
            | Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        self.area.connect("draw", self.on_draw)
        self.area.connect("motion-notify-event", self.on_motion)
        self.area.connect("enter-notify-event", self.on_enter)
        self.area.connect("leave-notify-event", self.on_leave)
        self.area.connect("button-press-event", self.on_button_press)
        self.area.connect("button-release-event", self.on_button_release)
        self.area.connect("scroll-event", self.on_scroll)
        self.scroller.connect("size-allocate", self.on_viewport_resize)
        self.scroller.add(self.area)

        # A fixed hint stays out of the way of the pointer and the selection, unlike a
        # GTK tooltip, which follows the cursor. It sits at the bottom right of the page view.
        overlay = Gtk.Overlay()
        overlay.add(self.scroller)
        self.hint = Gtk.Label(
            label="Drag to select a region; drag inside it to move, a handle to resize\n"
                  "Esc clears; arrow keys nudge (Shift for 10 pt); Enter saves"
        )
        self.hint.set_xalign(0.0)
        self.hint.set_halign(Gtk.Align.END)
        self.hint.set_valign(Gtk.Align.END)
        self.hint.set_margin_end(HINT_MARGIN)
        self.hint.set_margin_bottom(HINT_MARGIN)
        self.hint.set_no_show_all(True)
        self.hint.get_style_context().add_class("crop-hint")
        self._hint_style = Gtk.CssProvider()
        self._hint_style.load_from_data(
            b".crop-hint { background-color: rgba(0, 0, 0, 0.78); color: #ffffff;"
            b" border-radius: 6px; padding: 6px 10px; }"
        )
        self.hint.get_style_context().add_provider(
            self._hint_style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        overlay.add_overlay(self.hint)
        body.pack_start(overlay, True, True, 0)

        status = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        status.set_margin_start(10)
        status.set_margin_end(10)
        status.set_margin_top(4)
        status.set_margin_bottom(4)
        self.status_label = Gtk.Label(label="loading…")
        self.status_label.set_xalign(0.0)
        self.cursor_label = Gtk.Label(label="")
        self.cursor_label.set_xalign(1.0)
        status.pack_start(self.status_label, True, True, 0)
        status.pack_end(self.cursor_label, False, False, 0)
        body.pack_end(status, False, False, 0)

    @staticmethod
    def _button(label, tooltip, callback):
        """Return a header button with `label` wired to `callback`."""
        button = Gtk.Button(label=label)
        button.set_tooltip_text(tooltip)
        button.connect("clicked", callback)
        return button

    # --- page and zoom -------------------------------------------------

    def load_page(self):
        """Show `self.page`, refitting when in fit mode, and scroll back to the top."""
        self.header.set_subtitle(f"page {self.page} of {self.renderer.pages}")
        self._syncing = True
        self.page_spin.set_value(self.page)
        self._syncing = False
        self.prev_button.set_sensitive(self.page > 1)
        self.next_button.set_sensitive(self.page < self.renderer.pages)
        if self.surface is None and self.fit_mode:
            # First load: fit before drawing, so the surface size request cannot grow the
            # window past its default size before the viewport is known.
            self.refit_page()
        else:
            self.render_page()
            if self.fit_mode:
                self.refit_page()
        self.scroller.get_hadjustment().set_value(0)
        self.scroller.get_vadjustment().set_value(0)

    def set_page(self, page):
        """Go to `page`, clamped to the document."""
        page = min(max(page, 1), self.renderer.pages)
        if page == self.page:
            return
        self.page = page
        self.clear_selection()
        self.load_page()

    def fit_page(self, button=None):
        """Fit the page to the window and keep it fitted while the window resizes."""
        self.fit_mode = True
        self.refit_page()

    def refit_page(self):
        """Compute the fit zoom, retrying until the window has a real size."""
        if not self.fit_mode:
            return False
        allocation = self.scroller.get_allocation()
        if allocation.width < 100 or allocation.height < 100:
            if not self._refit_pending:
                self._refit_pending = True
                GLib.timeout_add(50, self._retry_refit)
            return False
        width, height = self.renderer.page_size(self.page)
        scale = min((allocation.width - FIT_PADDING) / width,
                    (allocation.height - FIT_PADDING) / height)
        scale = min(max(scale, ZOOM_MIN), ZOOM_MAX)
        if abs(scale - self.scale) > 0.005:
            self.scale = scale
            self.render_page()
        return False

    def _retry_refit(self):
        """Run a deferred fit once the window has been allocated."""
        self._refit_pending = False
        self.refit_page()
        return False

    def on_viewport_resize(self, widget, allocation):
        """Keep the page fitted while the window is resized."""
        if self.fit_mode:
            self.refit_page()

    def set_scale(self, scale):
        """Set the zoom, clamped to the supported range."""
        self.fit_mode = False
        self._drag = None
        self.scale = min(max(scale, ZOOM_MIN), ZOOM_MAX)
        self.render_page()

    def zoom_at(self, factor, x, y):
        """Zoom by `factor` while keeping the page point under canvas pixel (x, y) in place."""
        scale = min(max(self.scale * factor, ZOOM_MIN), ZOOM_MAX)
        if abs(scale - self.scale) < 1e-9:
            return
        anchor = self.point_at(x, y)
        view_x = x - self.scroller.get_hadjustment().get_value()
        view_y = y - self.scroller.get_vadjustment().get_value()
        self.set_scale(scale)
        GLib.idle_add(self._restore_anchor, anchor, view_x, view_y)

    def _restore_anchor(self, anchor, view_x, view_y):
        """Scroll so `anchor`, a page point, sits under viewport pixel (view_x, view_y)."""
        left, top = crop_selection.anchor_scroll(anchor, self.scale, view_x, view_y)
        self.scroller.get_hadjustment().set_value(left)
        self.scroller.get_vadjustment().set_value(top)
        self.update_status()
        return False

    def render_page(self):
        """Render the page at the current zoom and size the canvas to it."""
        width, height = self.page_size()
        try:
            self.surface = self.renderer.render(self.page, self.scale, self.device_scale)
        except Exception as error:  # a broken page should not take the window down
            self.surface = None
            self.status_label.set_text(f"render failed: {error}")
            return
        self.area.set_size_request(max(1, round(width * self.scale)),
                                   max(1, round(height * self.scale)))
        self.area.queue_draw()
        self.update_status()

    # --- coordinates ---------------------------------------------------

    def page_size(self):
        """Return the current page size in points."""
        return self.renderer.page_size(self.page)

    def point_at(self, x, y):
        """Return the page point (in points) under canvas pixel (x, y).

        The drawing area's input window spans the whole page and moves with the scrolled
        content, so GTK reports pointer positions in canvas coordinates. The scroll
        adjustments are already included and must not be added again.
        """
        return x / self.scale, y / self.scale

    def update_status(self):
        """Refresh the page, zoom and selection summary in the status bar."""
        width, height = self.page_size()
        text = (
            f"page {self.page}/{self.renderer.pages}   "
            f"{width:.0f}×{height:.0f} pt   "
            f"{width * 25.4 / 72:.0f}×{height * 25.4 / 72:.0f} mm   "
            f"zoom {self.scale * 100:.0f}%"
        )
        if self.selection is not None:
            left, top, right, bottom = self.selection
            mm_width, mm_height = crop_selection.size_mm(self.selection)
            text += (f"   selection {right - left:.0f}×{bottom - top:.0f} pt "
                     f"({mm_width:.1f}×{mm_height:.1f} mm) at ({left:.0f}, {top:.0f})")
        else:
            text += "   drag to select a region"
        self.zoom_label.set_text(f"{self.scale * 100:.0f}%")
        self.status_label.set_text(text)
        self.save_button.set_sensitive(self.selection is not None)

    # --- selection -----------------------------------------------------

    def clear_selection(self):
        """Drop the selection and repaint."""
        if self.selection is None and self._drag is None:
            return
        self.selection = None
        self._drag = None
        self.area.queue_draw()
        self.update_status()

    def _selection_tolerance(self):
        """Return the handle hit radius in page points."""
        return HIT_PX / self.scale

    def _apply_drag(self, x, y):
        """Update the selection from the pointer while a drag is in progress."""
        if self._drag is None:
            return
        width, height = self.page_size()
        mode = self._drag["mode"]
        if mode == "new":
            start_x, start_y = self._drag["start"]
            self.selection = crop_selection.normalize((start_x, start_y, x, y), width, height)
        elif mode == "move":
            start_x, start_y = self._drag["start"]
            self.selection = crop_selection.move(
                self._drag["origin"], x - start_x, y - start_y, width, height,
            )
        else:
            self.selection = crop_selection.resize(
                self._drag["origin"], self._drag["handle"], x, y, width, height,
            )

    def on_button_press(self, widget, event):
        """Start a new selection, move the existing one, or resize from a handle."""
        if event.button != 1:
            return False
        self._hide_hint()
        self.area.grab_focus()
        x, y = self.point_at(event.x, event.y)
        target = crop_selection.hit(self.selection, x, y, self._selection_tolerance())
        if target is not None and target != "inside":
            mode, handle = "resize", target
        elif target == "inside":
            mode, handle = "move", None
        else:
            mode, handle, self.selection = "new", None, None
        self._drag = {
            "mode": mode,
            "handle": handle,
            "start": (x, y),
            "origin": self.selection,
        }
        self._apply_drag(x, y)
        self.area.queue_draw()
        self.update_status()
        return True

    def on_button_release(self, widget, event):
        """Finish a drag, snapping the selection to the crop the tool will write."""
        if event.button != 1 or self._drag is None:
            return False
        self._drag = None
        if not crop_selection.usable(self.selection):
            self.selection = None
        elif self.selection is not None:
            self.selection = crop_selection.snap(self.selection)
        self.area.queue_draw()
        self.update_status()
        return True

    def draw_selection(self, context):
        """Draw the selection fill, dashed border and resize handles."""
        box = self.selection
        if box is None:
            return
        scale = self.scale
        left, top, right, bottom = (value * scale for value in box)
        context.save()
        context.rectangle(left, top, right - left, bottom - top)
        context.set_source_rgba(0.15, 0.45, 0.9, 0.12)
        context.fill_preserve()
        context.set_source_rgb(1.0, 1.0, 1.0)
        context.set_line_width(2.5)
        context.stroke_preserve()
        context.set_dash([5, 3])
        context.set_source_rgb(0.0, 0.0, 0.0)
        context.set_line_width(1.0)
        context.stroke()
        context.restore()
        for handle_x, handle_y in crop_selection.handle_points(box).values():
            context.rectangle(handle_x * scale - HANDLE_PX, handle_y * scale - HANDLE_PX,
                              HANDLE_PX * 2, HANDLE_PX * 2)
            context.set_source_rgb(1.0, 1.0, 1.0)
            context.fill_preserve()
            context.set_source_rgb(0.0, 0.0, 0.0)
            context.set_line_width(1.0)
            context.stroke()

    # --- saving --------------------------------------------------------

    def on_save(self, button):
        """Open the save dialog for the current selection."""
        self.save_crop()

    def save_crop(self):
        """Ask where to write the selection, then write it."""
        if self.selection is None:
            self._report("select a region first")
            return
        try:
            self.out_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.out_dir = self.pdf.parent
        dialog = Gtk.FileChooserDialog(
            title="Save crop", transient_for=self, action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.ACCEPT)
        dialog.set_do_overwrite_confirmation(True)
        dialog.set_current_folder(str(self.out_dir))
        svg_filter = Gtk.FileFilter()
        svg_filter.set_name("SVG vector crop (*.svg)")
        svg_filter.add_pattern("*.svg")
        png_filter = Gtk.FileFilter()
        png_filter.set_name("PNG image (*.png)")
        png_filter.add_pattern("*.png")
        dialog.add_filter(svg_filter)
        dialog.add_filter(png_filter)
        dialog.set_filter(svg_filter)
        dialog.set_current_name(crop_writer.suggested_name(self.page) + ".svg")

        extra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        extra.pack_start(Gtk.Label(label="PNG resolution:"), False, False, 0)
        dpi = Gtk.SpinButton.new_with_range(72, 1200, 6)
        dpi.set_value(self.png_dpi)
        dpi.set_tooltip_text("Pixels per inch for a PNG; the SVG is resolution independent")
        extra.pack_start(dpi, False, False, 0)
        extra.pack_start(Gtk.Label(label="dpi"), False, False, 0)
        extra.show_all()
        dialog.set_extra_widget(extra)

        response = dialog.run()
        filename = dialog.get_filename()
        chosen = dialog.get_filter().get_name() if dialog.get_filter() else ""
        self.png_dpi = int(dpi.get_value())
        dialog.destroy()
        if response != Gtk.ResponseType.ACCEPT or not filename:
            return
        self.write_crop(self._with_suffix(Path(filename), chosen))

    @staticmethod
    def _with_suffix(path, filter_name):
        """Return `path` with the suffix implied by the file filter when it has none."""
        if path.suffix.lower() in (".svg", ".png"):
            return path
        return path.with_suffix(".png" if "PNG" in filter_name else ".svg")

    def write_crop(self, path):
        """Write the selection to `path` and report the result in the status bar."""
        try:
            crop, pixels = crop_writer.write_crop(
                self.pdf, self.page, self.selection, path, self.png_dpi, self.page_size(),
            )
        except Exception as error:  # a bad path or a huge raster should not take the window down
            self._report(f"could not write {path.name}: {error}")
            return
        if pixels:
            self._report(f"wrote {path} ({crop[2]}×{crop[3]} pt, {pixels[0]}×{pixels[1]} px "
                         f"at {self.png_dpi} dpi)")
        else:
            self._report(f"wrote {path} ({crop[2]}×{crop[3]} pt)")

    def _report(self, message):
        """Show `message` in the status bar for a few seconds."""
        if self._status_timer:
            GLib.source_remove(self._status_timer)
        self.status_label.set_text(message)
        self._status_timer = GLib.timeout_add(6000, self._clear_report)

    def _clear_report(self):
        """Return the status bar to the page and selection summary."""
        self._status_timer = 0
        self.update_status()
        return False

    # --- signals -------------------------------------------------------

    def on_draw(self, widget, context):
        """Paint the page surface over the grey background, then the selection."""
        context.set_source_rgb(*BACKGROUND)
        context.paint()
        if self.surface is not None:
            context.set_source_surface(self.surface, 0, 0)
            context.get_source().set_filter(cairo.FILTER_GOOD)
            context.paint()
        self.draw_selection(context)
        return False

    def on_enter(self, widget, event):
        """Show the fixed help hint at the bottom right of the page view."""
        self.hint.show()
        return False

    def _hide_hint(self):
        """Hide the fixed help hint."""
        self.hint.hide()

    def on_motion(self, widget, event):
        """Report the pointer, drag the selection, and choose a cursor shape."""
        width, height = self.page_size()
        x, y = self.point_at(event.x, event.y)
        if self._drag is not None and event.state & Gdk.ModifierType.BUTTON1_MASK:
            self._apply_drag(x, y)
            self.area.queue_draw()
            self.update_status()
        inside = 0 <= x <= width and 0 <= y <= height
        self.cursor_label.set_text(f"{x:.1f}, {y:.1f} pt" if inside else "")
        self._update_cursor(x, y)
        return False

    def _update_cursor(self, x, y):
        """Set the canvas cursor to match what a click here would do."""
        if self._drag is not None:
            mode = self._drag["mode"]
            name = ("crosshair" if mode == "new"
                    else crop_selection.CURSORS.get(self._drag["handle"], "fleur"))
        else:
            target = crop_selection.hit(self.selection, x, y, self._selection_tolerance())
            name = crop_selection.CURSORS.get(target, "crosshair")
        self._set_cursor(name)

    def _set_cursor(self, name):
        """Set the canvas cursor to `name`, ignoring one the theme does not have."""
        if name == self._cursor_name or self.area.get_window() is None:
            return
        try:
            cursor = Gdk.Cursor.new_from_name(self.get_display(), name)
        except GLib.Error:
            return
        self.area.get_window().set_cursor(cursor)
        self._cursor_name = name

    def on_leave(self, widget, event):
        """Clear the pointer read-out and reset the cursor when it leaves the canvas."""
        self.cursor_label.set_text("")
        self._set_cursor("default")
        self._hide_hint()
        return False

    def on_scroll(self, widget, event):
        """Ctrl+scroll zooms around the pointer; plain scroll goes to the scrolled window."""
        if not event.state & Gdk.ModifierType.CONTROL_MASK:
            return False
        if event.direction == Gdk.ScrollDirection.UP:
            factor = ZOOM_STEP
        elif event.direction == Gdk.ScrollDirection.DOWN:
            factor = 1 / ZOOM_STEP
        elif event.direction == Gdk.ScrollDirection.SMOOTH and event.delta_y:
            factor = ZOOM_STEP if event.delta_y < 0 else 1 / ZOOM_STEP
        else:
            return False
        self.zoom_at(factor, event.x, event.y)
        return True

    def on_key(self, widget, event):
        """Selection, save, page and zoom keys."""
        key = event.keyval
        if key == Gdk.KEY_Escape:
            self.clear_selection()
        elif key in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down):
            if self.selection is None:
                return False
            step = 10 if event.state & Gdk.ModifierType.SHIFT_MASK else 1
            dx = -step if key == Gdk.KEY_Left else step if key == Gdk.KEY_Right else 0
            dy = -step if key == Gdk.KEY_Up else step if key == Gdk.KEY_Down else 0
            width, height = self.page_size()
            self.selection = crop_selection.move(self.selection, dx, dy, width, height)
            self.area.queue_draw()
            self.update_status()
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.save_crop()
        elif key in (Gdk.KEY_Page_Down, Gdk.KEY_KP_Page_Down):
            self.set_page(self.page + 1)
        elif key in (Gdk.KEY_Page_Up, Gdk.KEY_KP_Page_Up):
            self.set_page(self.page - 1)
        elif key in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self.on_zoom_in(None)
        elif key in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.on_zoom_out(None)
        elif key == Gdk.KEY_0:
            self.on_fit(None)
        elif key == Gdk.KEY_1:
            self.on_actual(None)
        elif key == Gdk.KEY_o and event.state & Gdk.ModifierType.CONTROL_MASK:
            self.on_open_other(None)
        else:
            return False
        return True

    def on_open_other(self, button):
        """Return to the loader to choose another datasheet."""
        if self.loader is None:
            return
        self.loader.present()
        self.destroy()

    def on_destroy(self, widget):
        """Show the loader again when a crop window closes."""
        if self.loader is not None:
            self.loader.present()

    def on_scale_factor(self, widget, parameter):
        """Re-render when the window moves to a screen with a different scale factor."""
        self.device_scale = self.get_scale_factor()
        if self.surface is not None:
            self.render_page()

    def on_spin(self, spin):
        """Follow the page spin button."""
        if not self._syncing:
            self.set_page(int(spin.get_value()))

    def on_prev(self, button):
        """Go to the previous page."""
        self.set_page(self.page - 1)

    def on_next(self, button):
        """Go to the next page."""
        self.set_page(self.page + 1)

    def on_fit(self, button):
        """Fit the page to the window."""
        self.fit_page()

    def on_actual(self, button):
        """Show the page at one pixel per point."""
        self.set_scale(1.0)

    def on_zoom_in(self, button):
        """Zoom in around the canvas centre."""
        self._zoom_center(ZOOM_STEP)

    def on_zoom_out(self, button):
        """Zoom out around the canvas centre."""
        self._zoom_center(1 / ZOOM_STEP)

    def _zoom_center(self, factor):
        """Zoom around the middle of the visible part of the page."""
        allocation = self.scroller.get_allocation()
        left = self.scroller.get_hadjustment().get_value()
        top = self.scroller.get_vadjustment().get_value()
        self.zoom_at(factor, left + allocation.width / 2, top + allocation.height / 2)


class LoaderWindow(Gtk.ApplicationWindow):
    """Choose a datasheet PDF, from the collection or a file chooser."""

    def __init__(self, application, page=1):
        """Build the loader; new crop windows start on `page`."""
        super().__init__(application=application)
        self.page = page
        self.set_default_size(560, 680)
        self.set_position(Gtk.WindowPosition.CENTER)
        self._build_ui()
        self._fill()
        self.show_all()

    def _build_ui(self):
        """Create the header, search entry, PDF list and status bar."""
        header = Gtk.HeaderBar(show_close_button=True)
        header.set_title("Datasheet crops")
        header.set_subtitle("choose a PDF to crop")
        self.set_titlebar(header)
        self.open_button = self._button("Open…", "Open any PDF (Ctrl+O)",
                                        self.on_open_clicked)
        header.pack_end(self.open_button)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        body.set_margin_start(12)
        body.set_margin_end(12)
        body.set_margin_top(10)
        body.set_margin_bottom(10)
        self.add(body)

        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search parts")
        self.search.connect("search-changed", self.on_search_changed)
        body.pack_start(self.search, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.listbox = Gtk.ListBox()
        self.listbox.set_activate_on_single_click(False)
        self.listbox.set_filter_func(self._visible)
        self.listbox.connect("row-activated", self.on_row_activated)
        scroller.add(self.listbox)
        body.pack_start(scroller, True, True, 0)

        self.status = Gtk.Label(label="")
        self.status.set_xalign(0.0)
        self.status.set_line_wrap(True)
        body.pack_end(self.status, False, False, 0)

        self.connect("key-press-event", self.on_key)
        # Drag a PDF from the file manager onto the window to open it.
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.connect("drag-data-received", self.on_drag_data)

    @staticmethod
    def _button(label, tooltip, callback):
        """Return a header button with `label` wired to `callback`."""
        button = Gtk.Button(label=label)
        button.set_tooltip_text(tooltip)
        button.connect("clicked", callback)
        return button

    def _fill(self):
        """Fill the list with the PDFs found under the collection's `parts/` folder."""
        pdfs = list_pdfs()
        for pdf in pdfs:
            row = Gtk.ListBoxRow()
            row.pdf = pdf
            row.search_text = f"{pdf.parent.name} {pdf.name}".lower()
            label = Gtk.Label()
            relative = GLib.markup_escape_text(str(pdf.relative_to(PARTS_DIR)))
            label.set_markup(f"<b>{GLib.markup_escape_text(pdf.parent.name)}</b>\n"
                             f"<small>{relative}</small>")
            label.set_xalign(0.0)
            label.set_margin_top(6)
            label.set_margin_bottom(6)
            label.set_margin_start(6)
            label.set_margin_end(6)
            row.add(label)
            self.listbox.add(row)
        self.listbox.show_all()
        if pdfs:
            self.status.set_text(f"{len(pdfs)} datasheets under {PARTS_DIR}")
        else:
            self.status.set_text(f"no PDFs under {PARTS_DIR}; use Open…")

    def _visible(self, row):
        """Return whether `row` matches the search entry."""
        query = self.search.get_text().strip().lower()
        return not query or query in row.search_text

    def on_search_changed(self, entry):
        """Re-apply the search filter."""
        self.listbox.invalidate_filter()

    def on_row_activated(self, listbox, row):
        """Open the PDF of the activated row."""
        self.open_path(row.pdf)

    def on_open_clicked(self, button):
        """Ask for any PDF, then open it."""
        dialog = Gtk.FileChooserDialog(
            title="Open datasheet", transient_for=self, action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Open", Gtk.ResponseType.ACCEPT)
        if PARTS_DIR.is_dir():
            dialog.set_current_folder(str(PARTS_DIR))
        pdf_filter = Gtk.FileFilter()
        pdf_filter.set_name("PDF (*.pdf)")
        pdf_filter.add_pattern("*.pdf")
        dialog.add_filter(pdf_filter)
        dialog.set_filter(pdf_filter)
        response = dialog.run()
        filename = dialog.get_filename()
        dialog.destroy()
        if response == Gtk.ResponseType.ACCEPT and filename:
            self.open_path(Path(filename))

    def open_path(self, path):
        """Open `path` in a crop window, keeping this loader behind it."""
        try:
            pdf = resolve_pdf(path)
            renderer = PageRenderer(pdf)
        except SystemExit as error:
            self.status.set_text(str(error))
            return
        except Exception as error:  # a broken PDF should not take the loader down
            self.status.set_text(f"could not open {Path(path).name}: {error}")
            return
        self.status.set_text(f"opening {pdf.name}…")
        self.hide()
        window = CropWindow(self.get_application(), pdf, renderer, self.page, loader=self)
        window.present()

    def on_drag_data(self, widget, context, x, y, data, info, time):
        """Open the first dropped PDF URI."""
        uris = data.get_uris()
        context.finish(True, False, time)
        if uris:
            path, _host = GLib.filename_from_uri(uris[0])
            if path:
                self.open_path(Path(path))

    def on_key(self, widget, event):
        """Ctrl+O opens a file chooser."""
        if event.keyval == Gdk.KEY_o and event.state & Gdk.ModifierType.CONTROL_MASK:
            self.on_open_clicked(None)
            return True
        return False


def main():
    """Open the crop window, or the loader when no path is given."""
    arguments = parse_args()
    settings = Gtk.Settings.get_default()
    if settings is not None:
        settings.set_property("gtk-tooltip-timeout", TOOLTIP_TIMEOUT_MS)
    pdf = resolve_pdf(arguments.path) if arguments.path is not None else None
    renderer = PageRenderer(pdf) if pdf is not None else None
    application = Gtk.Application(application_id="io.github.partsmcp.cropgui")

    def on_activate(app):
        if pdf is None:
            LoaderWindow(app, arguments.page).present()
        else:
            CropWindow(app, pdf, renderer, arguments.page).present()

    application.connect("activate", on_activate)
    return application.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
