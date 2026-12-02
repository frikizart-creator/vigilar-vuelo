# Vigilante de vuelos EZE → Florianópolis

Revisa Turismocity cada ~10 minutos (10/01–24/01 y 08/01–24/01, 1 pasajero, en USD)
y te avisa al celular por ntfy cuando baja el precio. Se apaga solo después del 17/12/2026.

## Puesta en marcha (una sola vez)

1. **ntfy en el celular:** instalá la app ntfy, tocá "+" y suscribite al canal
   `vuelos-fln-fu8wndezo79gjq`.
2. **Repositorio:** en github.com → "New repository" → nombre `vigilar-vuelo` →
   **Public** → "Create repository".
3. **Subir archivos:** en el repo, "uploading an existing file" y arrastrá
   `vigilar.py`, `config.json` y `LEEME.md` → "Commit changes".
4. **Workflow:** "Add file" → "Create new file" → nombre
   `.github/workflows/vigilar.yml` → pegá el contenido del archivo
   `.github/workflows/vigilar.yml` → "Commit changes".
5. **Secreto:** Settings → Secrets and variables → Actions → "New repository secret"
   → Name `NTFY_TOPIC`, Secret `vuelos-fln-fu8wndezo79gjq`.
6. **Arrancar:** pestaña Actions → "Vigilar vuelo" → "Run workflow".
   En unos minutos te llega "Vigilando ..." al celular.

## Avisos que vas a recibir

- **Vigilando ...**: al arrancar, con el precio actual.
- **¡Bajó! ...**: cuando el precio es menor que en la revisión anterior.
  Tocando la notificación abrís la búsqueda en Turismocity.
- **Vigilante con problemas**: si falla 3 veces seguidas (por ejemplo, si Turismocity lo bloquea).

## Cambiar algo

- Fechas, búsquedas o fecha de corte: editar `config.json`.
- Frenarlo antes: Actions → "Vigilar vuelo" → "..." → "Disable workflow".
