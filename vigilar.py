"""
Vigila el precio más barato de uno o más vuelos en Turismocity y avisa por ntfy
cuando baja.

Variables de entorno:
  NTFY_TOPIC        canal de ntfy al que se mandan los avisos (obligatorio para avisar)
  DURACION_MINUTOS  cuánto tiempo seguir revisando antes de salir (default 340 = ~5h40m)
  UNA_VEZ=1         revisa una sola vez y sale (para pruebas)
"""

import base64
import json
import os
import random
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

CARPETA = Path(__file__).parent
CONFIG = json.loads((CARPETA / "config.json").read_text(encoding="utf-8"))
ARCHIVO_ESTADO = CARPETA / "estado.json"

ARG = timezone(timedelta(hours=-3))


def ahora():
    return datetime.now(ARG)


def log(msg):
    print(f"[{ahora():%d/%m %H:%M:%S}] {msg}", flush=True)


def cargar_estado():
    if ARCHIVO_ESTADO.exists():
        return json.loads(ARCHIVO_ESTADO.read_text(encoding="utf-8"))
    return {}


def guardar_estado(estado):
    ARCHIVO_ESTADO.write_text(json.dumps(estado, indent=2, ensure_ascii=False), encoding="utf-8")


def avisar(titulo, mensaje, url=None, prioridad="default", etiquetas="airplane"):
    topic = os.environ.get("NTFY_TOPIC")
    log(f"AVISO: {titulo} | {mensaje}")
    if not topic:
        log("  (NTFY_TOPIC no configurado, no se envía)")
        return
    req = urllib.request.Request(
        f"https://ntfy.sh/{topic}",
        data=mensaje.encode("utf-8"),
        method="POST",
    )
    # ntfy acepta encabezados UTF-8 con el formato RFC 2047
    req.add_header("Title", "=?UTF-8?B?" + base64.b64encode(titulo.encode()).decode() + "?=")
    req.add_header("Priority", prioridad)
    req.add_header("Tags", etiquetas)
    if url:
        req.add_header("Click", url)
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:  # no cortar el loop por un aviso fallido
        log(f"  Error enviando aviso: {e}")


def numero(texto):
    return int(texto.replace(".", "").replace(",", ""))


def leer_precio(page, url):
    """Abre la búsqueda y devuelve el precio más barato (int) o lanza excepción."""
    page.goto(url, wait_until="domcontentloaded", timeout=60_000)

    ultimo, estable, inicio = None, 0, time.time()
    while time.time() - inicio < 150:
        time.sleep(5)
        texto = page.inner_text("body")
        if "Just a moment" in texto or "Verify you are human" in texto:
            raise RuntimeError("Turismocity mostró una verificación anti-bots")
        m = re.search(r"Más barato\s*USD\s*([\d.]+)", texto) or re.search(
            r"Precio\s*USD\s*([\d.]+)\s*[–-]", texto
        )
        if not m:
            continue
        precio = numero(m.group(1))
        # los resultados van llegando de a poco: esperamos que el precio se estabilice
        if precio == ultimo:
            estable += 1
            if estable >= 3:
                return precio
        else:
            ultimo, estable = precio, 0
    if ultimo is not None:
        return ultimo
    raise RuntimeError("No encontré el precio en la página")


def revisar(page, estado):
    for b in CONFIG["busquedas"]:
        nombre, url = b["nombre"], b["url"]
        e = estado.setdefault(nombre, {"fallos": 0})
        try:
            precio = leer_precio(page, url)
        except Exception as ex:
            e["fallos"] = e.get("fallos", 0) + 1
            log(f"{nombre}: ERROR ({e['fallos']} seguidos) {ex}")
            if e["fallos"] == 3:
                avisar(
                    "Vigilante de vuelos con problemas",
                    f"No pude leer el precio de {nombre} 3 veces seguidas. Último error: {ex}",
                    url,
                    prioridad="high",
                    etiquetas="warning",
                )
            continue

        if e.get("fallos", 0) >= 3:
            avisar("Vigilante de vuelos funcionando de nuevo", f"{nombre}: USD {precio}", url, etiquetas="white_check_mark")
        e["fallos"] = 0

        anterior = e.get("ultimo")
        minimo = e.get("minimo")
        log(f"{nombre}: USD {precio} (antes {anterior}, mínimo {minimo})")

        if anterior is None:
            avisar(f"Vigilando {nombre}", f"Precio actual: USD {precio}. Te aviso cuando baje.", url)
        elif precio < anterior:
            nuevo_min = minimo is None or precio < minimo
            avisar(
                f"¡Bajó! {nombre}: USD {precio}",
                f"Antes USD {anterior} (-USD {anterior - precio})."
                + (" ¡Es el más barato que vi!" if nuevo_min else f" El mínimo visto fue USD {minimo}."),
                url,
                prioridad="urgent" if nuevo_min else "high",
                etiquetas="airplane,moneybag",
            )

        e["ultimo"] = precio
        e["minimo"] = precio if minimo is None else min(minimo, precio)
        e["revisado"] = ahora().isoformat(timespec="minutes")


def main():
    hasta = date.fromisoformat(CONFIG["vigilar_hasta"])
    if ahora().date() > hasta:
        log(f"Pasó la fecha límite ({hasta}). No reviso más.")
        return

    una_vez = os.environ.get("UNA_VEZ") == "1"
    fin = time.time() + int(os.environ.get("DURACION_MINUTOS", "340")) * 60
    intervalo = CONFIG.get("intervalo_minutos", 10) * 60

    estado = cargar_estado()
    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True, channel="chromium")
        contexto = navegador.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            viewport={"width": 1366, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = contexto.new_page()
        while True:
            revisar(page, estado)
            guardar_estado(estado)
            if una_vez or ahora().date() > hasta:
                break
            espera = intervalo + random.randint(-60, 60)
            if time.time() + espera > fin:
                break
            log(f"Próxima revisión en {espera // 60} min {espera % 60} s")
            time.sleep(espera)
        navegador.close()


if __name__ == "__main__":
    main()
