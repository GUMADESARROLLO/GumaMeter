"""Preferencias: contraseña de configuración e intervalo del latido."""

import json

import pytest

import settings


INICIAL = "clave-de-prueba"  # la real no se escribe en el repositorio: solo su huella en settings.py


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setenv("GUMAMETER_CONFIG", str(tmp_path))
    monkeypatch.setattr(settings, "CLAVE_INICIAL", settings.huella_clave(INICIAL))
    return tmp_path


def test_sin_archivo_valen_los_valores_por_defecto(carpeta):
    cfg, primera_vez = settings.Config.cargar()
    assert primera_vez is True
    assert cfg.latido_seg == 60
    assert cfg.clave == ""


def test_la_clave_inicial_es_la_que_trae_la_app(carpeta):
    cfg, _ = settings.Config.cargar()
    assert cfg.clave_correcta(INICIAL) is True
    assert cfg.clave_correcta(INICIAL.upper()) is False
    assert cfg.clave_correcta("") is False


def test_cambiar_la_clave_se_guarda_como_huella_y_reemplaza_a_la_inicial(carpeta):
    cfg, _ = settings.Config.cargar()
    cfg.cambiar_clave("otra-clave-9")
    cfg.guardar()
    guardado = (carpeta / "config.json").read_text(encoding="utf-8")
    assert "otra-clave-9" not in guardado
    nueva, primera_vez = settings.Config.cargar()
    assert primera_vez is False
    assert nueva.clave_correcta("otra-clave-9") is True
    assert nueva.clave_correcta(INICIAL) is False


def test_cada_huella_es_distinta_aunque_la_clave_sea_la_misma():
    assert settings.huella_clave("misma-clave") != settings.huella_clave("misma-clave")


def test_una_huella_dañada_en_el_archivo_no_abre_la_configuracion(carpeta):
    (carpeta / "config.json").write_text(json.dumps({"clave": "pbkdf2$x$y$z"}), encoding="utf-8")
    cfg, _ = settings.Config.cargar()
    assert cfg.clave_correcta("") is False
    assert cfg.clave_correcta(INICIAL) is False


def test_una_clave_que_no_es_huella_se_ignora_y_vale_la_inicial(carpeta):
    (carpeta / "config.json").write_text(json.dumps({"clave": "1234"}), encoding="utf-8")
    cfg, _ = settings.Config.cargar()
    assert cfg.clave == ""
    assert cfg.clave_correcta("1234") is False
    assert cfg.clave_correcta(INICIAL) is True


@pytest.mark.parametrize(
    "guardado, esperado",
    [(30, 30), (5, 15), (600, 120), ("90", 60), (True, 60), (None, 60)],
)
def test_el_latido_se_ajusta_al_rango_permitido(carpeta, guardado, esperado):
    (carpeta / "config.json").write_text(json.dumps({"latido_seg": guardado}), encoding="utf-8")
    cfg, _ = settings.Config.cargar()
    assert cfg.latido_seg == esperado


def test_el_latido_se_guarda_y_se_vuelve_a_leer(carpeta):
    cfg, _ = settings.Config.cargar()
    cfg.latido_seg = 45
    cfg.guardar()
    assert settings.Config.cargar()[0].latido_seg == 45
