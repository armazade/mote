from importlib.metadata import version

__version__ = version("mote-film")


def main() -> None:
    print(f"mote {__version__}")
