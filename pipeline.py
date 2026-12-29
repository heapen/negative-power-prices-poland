"""Run the whole project or only the selected steps.

python pipeline.py                    all steps
python pipeline.py clean database     only these two steps
python pipeline.py download --force   download again
"""
import argparse
import logging

from src.cleaning import clean_all
from src.database import create_database
from src.download import download_all
from src.plots import save_all_plots

STEPS = ["download", "clean", "database", "plots"]


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Project pipeline")
    parser.add_argument("steps", nargs="*", metavar="step",
                        help=f"one or more of: {', '.join(STEPS)}")
    parser.add_argument("--force", action="store_true",
                        help="download the raw files again")
    args = parser.parse_args()
    for step in args.steps:
        if step not in STEPS:
            parser.error(f"unknown step '{step}'")
    return args


def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(levelname)s | %(name)s | %(message)s")
    # matplotlib writes a lot of INFO messages that are not useful here
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    args = parse_arguments()
    selected = args.steps or STEPS

    # The order comes from STEPS, not from the order typed by the user
    for step in STEPS:
        if step not in selected:
            continue
        if step == "download":
            download_all(force=args.force)
        elif step == "clean":
            clean_all()
        elif step == "database":
            create_database()
        else:
            save_all_plots()


if __name__ == "__main__":
    main()
