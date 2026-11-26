"""Preferencias y sesión guardada.

- Preferencias (URL del servidor, iniciar con Windows, cada cuánto se envía el latido): ``%APPDATA%\\GumaMeter\\config.json``.
- Token: Administrador de credenciales de Windows (``keyring``). Nunca en texto plano.
- Contraseña de configuración: solo su huella (PBKDF2), nunca la contraseña.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

NOMBRE_APP = "GumaMeter"
SERVIDOR_POR_DEFECTO = "http://sac.umk.local"

NOMBRE_ANTERIOR = "SAC Estados"  # así se llamaba la app; ver migrar_nombre_anterior()

# Latido (señal de vida). El servidor pasa a Desconectado a los 3 minutos sin señal,
# por eso el máximo deja margen para un latido perdido.
LATIDO_POR_DEFECTO = 60
LATIDO_MIN = 15
LATIDO_MAX = 120

# Contraseña de configuración con la que sale la app. Aquí solo llega su huella (PBKDF2):
# la contraseña se escribe en .env y tools/generar_clave.py crea src/_clave_inicial.py
# (ninguno de los dos se sube a git). Se puede cambiar en cada equipo desde Configuración.
try:
    from _clave_inicial import CLAVE_INICIAL
except ImportError:
    CLAVE_INICIAL = ""  # sin generar: la configuración queda bloqueada hasta correr generar_clave.py
CLAVE_MIN = 6
_ITERACIONES = 200_000

_SERVICIO = NOMBRE_APP
_CUENTA = "sesion"


def carpeta_config() -> Path:
    # GUMAMETER_CONFIG permite aislar las pruebas y las ejecuciones de desarrollo.
    forzada = os.environ.get("GUMAMETER_CONFIG")
    if forzada:
        return Path(forzada)
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / NOMBRE_APP


def recurso(*partes: str) -> str:
    """Ruta a un archivo de ``assets``, tanto en desarrollo como dentro del .exe."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return str(base.joinpath("assets", *partes))


def huella_clave(clave: str) -> str:
    """Huella para guardar: ``pbkdf2$iteraciones$sal$resumen`` (la contraseña no se guarda)."""
    sal = os.urandom(16)
    resumen = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, _ITERACIONES)
    return f"pbkdf2${_ITERACIONES}${sal.hex()}${resumen.hex()}"


def _coincide(clave: str, huella: str) -> bool:
    try:
        tipo, iteraciones, sal, resumen = huella.split("$")
        if tipo != "pbkdf2":
            return False
        calculado = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(sal), int(iteraciones))
        return hmac.compare_digest(calculado, bytes.fromhex(resumen))
    except (ValueError, TypeError):
        return False


def _huella_valida(huella: object) -> bool:
    return isinstance(huella, str) and huella.startswith("pbkdf2$") and huella.count("$") == 3


def ajustar_latido(segundos: object) -> int:
    if not isinstance(segundos, int) or isinstance(segundos, bool):
        return LATIDO_POR_DEFECTO
    return max(LATIDO_MIN, min(LATIDO_MAX, segundos))


@dataclass
class Config:
    servidor: str = SERVIDOR_POR_DEFECTO
    iniciar_con_windows: bool = True
    latido_seg: int = LATIDO_POR_DEFECTO
    clave: str = ""  # huella de la contraseña de configuración; vacío = la inicial

    def clave_correcta(self, clave: str) -> bool:
        return _coincide(clave, self.clave or CLAVE_INICIAL)

    def cambiar_clave(self, nueva: str) -> None:
        self.clave = huella_clave(nueva)

    @classmethod
    def cargar(cls) -> tuple["Config", bool]:
        """Devuelve ``(config, es_primera_vez)``."""
        ruta = carpeta_config() / "config.json"
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls(), True
        cfg = cls()
        if isinstance(datos, dict):
            if isinstance(datos.get("servidor"), str) and datos["servidor"].strip():
                cfg.servidor = datos["servidor"].strip()
            if isinstance(datos.get("iniciar_con_windows"), bool):
                cfg.iniciar_con_windows = datos["iniciar_con_windows"]
            if "latido_seg" in datos:
                cfg.latido_seg = ajustar_latido(datos["latido_seg"])
            if _huella_valida(datos.get("clave")):
                cfg.clave = datos["clave"]
        return cfg, False

    def guardar(self) -> None:
        carpeta = carpeta_config()
        carpeta.mkdir(parents=True, exist_ok=True)
        ruta = carpeta / "config.json"
        temporal = ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        temporal.replace(ruta)


def migrar_nombre_anterior() -> None:
    """Trae la configuración y la sesión de cuando la app se llamaba "SAC Estados".

    Así quien ya la usaba no tiene que configurar el servidor ni iniciar sesión otra vez.
    """
    if os.environ.get("GUMAMETER_CONFIG"):
        return
    try:
        nueva = carpeta_config() / "config.json"
        vieja = carpeta_config().with_name(NOMBRE_ANTERIOR) / "config.json"
        if not nueva.exists() and vieja.exists():
            nueva.parent.mkdir(parents=True, exist_ok=True)
            nueva.write_bytes(vieja.read_bytes())
    except OSError:
        pass
    try:
        llavero = _llavero()
        crudo = llavero.get_password(NOMBRE_ANTERIOR, _CUENTA)
        if crudo:
            if not llavero.get_password(_SERVICIO, _CUENTA):
                llavero.set_password(_SERVICIO, _CUENTA, crudo)
            llavero.delete_password(NOMBRE_ANTERIOR, _CUENTA)
    except Exception:
        pass


# -- sesión (token) en el Administrador de credenciales ------------------------


@dataclass(frozen=True)
class SesionGuardada:
    token: str
    nombre: str
    username: str
    servidor: str


def _llavero():
    import keyring

    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring

        if not isinstance(keyring.get_keyring(), WinVaultKeyring):
            keyring.set_keyring(WinVaultKeyring())
    return keyring


def guardar_sesion(sesion: SesionGuardada) -> None:
    _llavero().set_password(_SERVICIO, _CUENTA, json.dumps(asdict(sesion), ensure_ascii=False))


def cargar_sesion() -> SesionGuardada | None:
    try:
        crudo = _llavero().get_password(_SERVICIO, _CUENTA)
        if not crudo:
            return None
        d = json.loads(crudo)
        return SesionGuardada(
            token=str(d["token"]),
            nombre=str(d.get("nombre", "")),
            username=str(d.get("username", "")),
            servidor=str(d.get("servidor", "")),
        )
    except Exception:
        return None


def borrar_sesion() -> None:
    try:
        _llavero().delete_password(_SERVICIO, _CUENTA)
    except Exception:
        pass
