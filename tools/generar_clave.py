"""Lee la contraseña de configuración del archivo ``.env`` y genera ``src/_clave_inicial.py``.

- ``.env`` (no se sube a git) tiene la contraseña en texto:  ``CLAVE_CONFIG=...``
- ``src/_clave_inicial.py`` (tampoco se sube) tiene solo su huella PBKDF2 y es lo que
  termina dentro del .exe. La contraseña en texto no sale de ``.env``.

``build.ps1`` lo ejecuta antes de compilar.  Uso:  python tools/generar_clave.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import settings  # noqa: E402

VARIABLE = "CLAVE_CONFIG"
DESTINO = RAIZ / "src" / "_clave_inicial.py"


def leer_env(ruta: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        valores[nombre.strip()] = valor
    return valores


def main() -> int:
    env = RAIZ / ".env"
    if not env.exists():
        print(f"Falta el archivo .env. Copia .env.example a .env y escribe la contraseña en {VARIABLE}.")
        return 1
    clave = leer_env(env).get(VARIABLE, "")
    if len(clave) < settings.CLAVE_MIN:
        print(f"{VARIABLE} en .env debe tener al menos {settings.CLAVE_MIN} caracteres.")
        return 1
    DESTINO.write_text(
        '"""Generado por tools/generar_clave.py a partir de .env. No se edita ni se sube a git."""\n\n'
        f'CLAVE_INICIAL = "{settings.huella_clave(clave)}"\n',
        encoding="utf-8",
    )
    print(f"Huella de la contraseña de configuración escrita en {DESTINO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
