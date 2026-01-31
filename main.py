import os
import sys


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    if base_dir not in sys.path:
        sys.path.append(base_dir)
    from app.main import main as app_main
    app_main()


if __name__ == "__main__":
    main()

