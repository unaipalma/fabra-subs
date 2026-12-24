"""Un sol programa per a la consola i per a la finestra (l'executable portable de Windows).

- Des d'una terminal (`fabra-subs video.mp4`) fa de consola, com sempre.
- Amb doble clic (sense arguments i amb la consola només per a ell) es torna a obrir sense consola, com a finestra.
- `--finestra` obre la finestra sempre; la resta d'arguments van a la CLI.
"""

from __future__ import annotations

import os
import sys


def _own_console() -> bool:
    """A Windows: la consola és només nostra (ens han obert amb doble clic, no des d'una terminal)?"""
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        pids = (ctypes.c_uint32 * 16)()
        n = ctypes.windll.kernel32.GetConsoleProcessList(pids, 16)
    except Exception:
        return False
    if n <= 0:
        return False
    mine = {os.getpid(), os.getppid()}  # amb --onefile, el carregador de PyInstaller és el pare
    return all(pids[i] in mine for i in range(min(n, 16)))


def _relaunch_without_console() -> bool:
    """Torna a obrir el mateix .exe amb --finestra i sense consola, i deixa que aquesta es tanqui.

    Amagar la consola no serveix amb el Windows Terminal (només es minimitza), així que obrim un procés nou
    que no en té cap. PYINSTALLER_RESET_ENVIRONMENT fa que es descomprimeixi pel seu compte.
    """
    import subprocess

    # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW. Sense DETACHED_PROCESS: amb aquell, el carregador de
    # PyInstaller es queda sense consola i Windows n'hi obre una de nova (provat al Windows Terminal).
    flags = 0x00000200 | 0x08000000
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    try:
        subprocess.Popen([sys.executable, "--finestra"], creationflags=flags, close_fds=True, env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    gui = "--finestra" in args
    if gui:
        args.remove("--finestra")
    elif not args and _own_console():
        if getattr(sys, "frozen", False) and _relaunch_without_console():
            return 0
        gui = True
    if gui:
        from .app.main import main as gui_main

        gui_main(args)
        return 0
    from .cli import main as cli_main

    return cli_main(args)


if __name__ == "__main__":
    sys.exit(main())
