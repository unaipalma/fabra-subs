# Punt d'entrada per a PyInstaller (Windows portable: consola i finestra en un sol .exe).
import sys

from fabra_subs.launcher import main

if __name__ == "__main__":
    sys.exit(main())
