# Pruebas

[English](README.md)

No las necesitas para usar el arreglo. Sirven para adaptarlo a otro panel o comprobar un cambio.

| Prueba | Qué responde | Qué cambia en tu sistema |
|---|---|---|
| `test_patch_vbt.py` | ¿El programa que modifica la VBT sigue bien? | Nada. Funciona en cualquier computadora. |
| `check-screen.sh` | ¿La pantalla aguanta apagarse o una suspensión? | Nada |
| `try-vbt.sh` | ¿Qué VBT modificada funciona con este panel? | Añade entradas a GRUB hasta que las quites |
| `check-rotation.sh` | ¿El acelerómetro y la bisagra informan bien? | Activa el aviso de la bisagra hasta reiniciar |

**Antes de empezar:** ten a mano un monitor externo o SSH, porque la pantalla interna puede quedarse negra. Suele volver
con una suspensión real. Ejecuta los comandos desde la carpeta del repositorio.

## 1. Después de cambiar lib/patch-vbt.py

```bash
python3 tests/test_patch_vbt.py
```

Debe terminar en `OK`. Usa una VBT inventada, así que no demuestra que vaya a funcionar con un panel real.

## 2. ¿Es el mismo problema?

Sin el arreglo instalado y con la pantalla interna visible (si está negra, suspende y reanuda primero):

```bash
bash tests/check-screen.sh
```

Si antes se veía y después queda negra, y esto la recupera, se comporta como la P8:

```bash
bash tests/check-screen.sh --suspend
```

Los resultados se añaden a `tests/results/summary.txt`. Con `--trace` guarda además lo que el driver i915 escribe en el
hardware; revisa esos archivos antes de compartirlos.

## 3. Encontrar una VBT que funcione

El arreglo no debe estar instalado. Si lo está, ejecuta `bash uninstall.sh` y reinicia antes.

1. `sudo bash tests/try-vbt.sh add`
2. Apaga por completo. Un reinicio, o una suspensión antes de la prueba, puede ocultar el problema.
3. Enciende, pulsa Esc para abrir el menú de GRUB y elige una entrada `P8 test`.
4. Anota si se ve la pantalla interna y ejecuta `bash tests/check-screen.sh`.
5. Repite desde el paso 2 con la siguiente entrada.
6. `sudo bash tests/try-vbt.sh remove`

| Entrada | Cambio | Resultado en la P8 probada |
|---|---|---|
| `keep-alive` | Nunca apagar, dormir, resetear ni cortar la energía del panel. **Es el arreglo.** | Funciona |
| `no-reset` | Igual, pero conserva los comandos de apagar imagen y dormir | Sin probar |
| `extra-reset` | Un reset más antes de los comandos de inicio | Sigue negra |
| `soft-reset` | Reset por comando DCS antes de los comandos de inicio | Sin probar |

`no-reset` es la más interesante: si funciona, la culpa es del reset o del corte de energía, y el panel podría dormir
con la pantalla apagada.

Para probar otra idea, añade una función a `VARIANTS` en `lib/patch-vbt.py` y su nombre a las dos listas de
`tests/try-vbt.sh`.

## 4. Rotación

```bash
bash tests/check-rotation.sh
```

Sigue las instrucciones de la pantalla. `tablet_mode` debe ser `yes` al plegar y `no` al volver a abrir. En la P8
probada, x ronda -450 con la bisagra abajo, e y ronda +450 con la bisagra a la izquierda.

## Añadir un panel

Si `keep-alive` funciona en tu equipo, abre un issue con:

- la salida de `sudo bash diagnose.sh`, ejecutado **sin** el arreglo instalado, porque incluye la huella del panel;
- `tests/results/summary.txt`;
- si aguanta un arranque en frío, apagar y encender la pantalla, suspender y conectar el HDMI.

Con eso se puede añadir el panel a `KNOWN_PANELS` en `lib/patch-vbt.py`.
