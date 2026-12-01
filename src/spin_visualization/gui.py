"""Optional desktop entry point; CLI and readers do not import Qt."""

import argparse
import os
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description="Desktop controls for ASTRO spin images and movies.")
    parser.add_argument("result", nargs="?", help="ASTRO MAT file (or use Open in the window)")
    args = parser.parse_args(argv)
    os.environ["QT_API"] = "pyside6"
    # VTK's embedded Linux render window requires an X11 window ID.
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
        if os.environ.get("WSL_DISTRO_NAME"):
            # Intel D3D12 can render a black embedded viewport under WSLg.
            # Set this before Qt/VTK create an OpenGL context.
            os.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
    try:
        from PySide6.QtWidgets import QApplication
        from .gui_window import SpinWindow
    except ImportError as exc:
        print(f"spin-gui: {exc}\nInstall the GUI extra: uv sync --locked --extra gui", file=sys.stderr)
        return 2
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Spin visualization")
    app.setStyle("Fusion")
    window = SpinWindow()
    # Top-level dialogs use the application font rather than the parent's font.
    app.setFont(window.font())
    window.show()
    if args.result:
        window.run_action(lambda: window.load_result(args.result))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
