import argparse
import sys
from importlib.metadata import version
from pathlib import Path

from mote_film import data

__version__ = version("mote-film")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="mote", description="Was this photo shot on film?")
    commands = parser.add_subparsers(dest="command")
    data_commands = commands.add_parser(
        "data", help="the photo manifest and the exam"
    ).add_subparsers(dest="data_command", required=True)

    add = data_commands.add_parser("add", help="list a folder of photos in the manifest")
    add.add_argument("folder", type=Path, help="data/film/<source> or data/digital/<source>")
    add.add_argument("--licence", required=True, help='for example "own photos" or "CC BY 4.0"')

    split = data_commands.add_parser("split", help="freeze the named sources as the exam (once)")
    split.add_argument("sources", nargs="+", help="source names, as shown by `mote data stats`")

    data_commands.add_parser("stats", help="count photos per label and per split")

    args = parser.parse_args(argv)
    if args.command is None:
        print(f"mote {__version__}")
        return

    root = Path.cwd()
    try:
        if args.data_command == "add":
            count = data.add_photos(root, args.folder, args.licence)
            print(f"added {count} photos to {data.MANIFEST}")
        elif args.data_command == "split":
            count = data.split(root, args.sources)
            print(f"wrote {count} exam photos to {data.EXAM}")
        else:
            print(data.stats(root))
    except data.DataError as error:
        print(f"mote: {error}", file=sys.stderr)
        raise SystemExit(1) from None
