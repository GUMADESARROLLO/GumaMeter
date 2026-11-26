"""Genera la huella de una contraseña de configuración.

Sirve para dejar una contraseña propia en el ``config.json`` de un equipo (campo ``"clave"``).
La contraseña con la que sale la app va en ``.env`` (ver ``tools/generar_clave.py``).

Uso:  python tools/huella_clave.py        (pide la contraseña sin mostrarla)
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import settings  # noqa: E402


def main() -> int:
    clave = getpass.getpass("Contraseña de configuración: ")
    if len(clave) < settings.CLAVE_MIN:
        print(f"Debe tener al menos {settings.CLAVE_MIN} caracteres.")
        return 1
    if clave != getpass.getpass("Repítela: "):
        print("No coinciden.")
        return 1
    print(settings.huella_clave(clave))
    return 0


if __name__ == "__main__":
    sys.exit(main())
