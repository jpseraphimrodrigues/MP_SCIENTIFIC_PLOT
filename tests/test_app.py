"""Splash screen, application icon and the check run on the packaged program."""

from scientific_plot_studio.app import selftest
from scientific_plot_studio.ui.branding import logo, splash_pixmap


def test_splash_and_icon_are_drawn(qapp):
    assert splash_pixmap().width() >= 400
    image = logo(256).toImage()
    assert image.width() == 256 and image.pixelColor(128, 20).alpha() == 255


def test_selftest_exports_every_format(qapp, tmp_path):
    assert selftest(tmp_path) == 0
    assert {path.suffix for path in tmp_path.iterdir()} == {
        ".png",
        ".svg",
        ".pdf",
        ".tiff",
        ".eps",
    }
