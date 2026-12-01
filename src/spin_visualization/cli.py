"""Command-line interface; no solver invocation or implicit output writes."""

import argparse
import json
import sys

from .reader import AstroResult


def parser():
    cli = argparse.ArgumentParser(description="View saved ASTRO spin dynamics with PyVista.")
    cli.add_argument("result", help="ASTRO production schema-2 or benchmark version-1 MAT file")
    cli.add_argument("--info", action="store_true", help="print metadata without creating a graphics window")
    cli.add_argument("--check-all", action="store_true", help="validate every saved frame and print metadata; no graphics")
    cli.add_argument("--frame", type=int, default=0, help="initial frame / first movie frame (zero-based)")
    cli.add_argument("--color", choices=("species", "sz"), default="species")
    cli.add_argument("--species", choices=("all", "gd", "tm"), default="all")
    cli.add_argument("--stride", type=int, default=1, help="display every Nth width and length site")
    cli.add_argument("--arrow-scale", type=float, default=0.85, help="arrow length divided by model-grid spacing")
    cli.add_argument("--view", choices=("oblique", "top"), default="oblique")
    cli.add_argument("--size", type=int, nargs=2, default=(1440, 1000), metavar=("WIDTH", "HEIGHT"))
    cli.add_argument("--fps", type=float, default=20, help="playback/movie frames per second; does not change physical time")
    output = cli.add_mutually_exclusive_group()
    output.add_argument("--screenshot", metavar="PNG", help="export a fresh PNG and JSON sidecar without opening a window")
    output.add_argument("--movie", metavar="MP4", help="export a fresh MP4 and JSON sidecar without opening a window")
    cli.add_argument("--end-frame", type=int, help="last movie frame, included even when the step does not land on it")
    cli.add_argument("--frame-step", type=int, default=1, help="keep every Nth saved frame in a movie")
    return cli


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    if (args.info or args.check_all) and (args.screenshot or args.movie):
        cli.error("--info/--check-all cannot be combined with an export")
    if not args.movie and (args.end_frame is not None or args.frame_step != 1):
        cli.error("--end-frame and --frame-step require --movie")
    try:
        with AstroResult(args.result) as result:
            if args.info or args.check_all:
                if args.check_all:
                    for index in range(result.n_frames):
                        result.frame(index)
                report = result.summary()
                report["validated_frames"] = int(result.n_frames) if args.check_all else 1
                print(json.dumps(report, indent=2))
                return 0
            # Metadata-only commands do not import graphics or touch a display.
            from .export import check_destination, export_mp4, export_png, movie_frames
            from .viewer import SpinViewer, ViewSettings

            settings = ViewSettings(color=args.color, species=args.species, stride=args.stride,
                                    arrow_scale=args.arrow_scale, view=args.view,
                                    width=args.size[0], height=args.size[1], fps=args.fps)
            if args.screenshot:
                check_destination(args.screenshot, ".png")
            if args.movie:
                check_destination(args.movie, ".mp4")
                movie_frames(int(result.n_frames), args.frame, args.end_frame, args.frame_step)
            with SpinViewer(result, settings, frame=args.frame,
                            off_screen=bool(args.screenshot or args.movie)) as viewer:
                if args.screenshot:
                    print(export_png(viewer, args.screenshot))
                elif args.movie:
                    print(export_mp4(viewer, args.movie, start=args.frame,
                                     stop=args.end_frame, step=args.frame_step))
                else:
                    viewer.show()
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"spin-view: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
