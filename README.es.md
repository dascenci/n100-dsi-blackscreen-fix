# Arreglo de la pantalla negra de la Topton P8 (Intel N100) en Linux

[English](README.md)

Arregla la pantalla interna DSI que se queda negra en Linux hasta que suspendes y reanudas, y hace que funcione la
rotación automática en modo tableta. Sin compilar el kernel, sin tocar la BIOS y sin suspender con `rtcwake` al arrancar.

> **Probado en un solo equipo:** una Topton P8 (N100, BIOS 5.25 del 11/06/2023) con Ubuntu 26.04.1, GNOME 50.1 y
> kernel 7.3.0-23. Koosmile P8, Kingnovy y otras portátiles parecidas de 8" pueden ser compatibles, pero nadie lo ha
> confirmado todavía.

## Síntomas

- Se ve el logo de la BIOS y la pantalla interna se pone negra al iniciar Linux. La luz de fondo puede seguir encendida.
- Un monitor externo por HDMI sí funciona.
- La pantalla interna vuelve al suspender y reanudar, y puede apagarse otra vez al cambiar la configuración de pantallas.
- El registro del kernel muestra `hback porch < 16 pixels`. (Es inofensivo y sigue saliendo con el arreglo.)
- La pantalla sale de lado o no gira en modo tableta.

## Instalar

Necesitas Ubuntu (o un sistema parecido con GRUB y `update-grub`). Ejecútalo desde tu sesión de escritorio, **sin** sudo;
pide la contraseña cuando hace falta.

```bash
git clone https://github.com/dascenci/n100-dsi-blackscreen-fix.git
cd n100-dsi-blackscreen-fix
bash install.sh
```

Después apaga el equipo por completo y vuelve a encenderlo.

| Opción | Efecto |
|---|---|
| `--screen-only` | Solo el arreglo de la pantalla negra. Úsala si no tienes GNOME o no quieres la parte de rotación. |
| `--untested-panel` | Continúa con un panel que no está en la lista de probados. Ver [Otros equipos](#otros-equipos). |
| `--yes` | No pide confirmación. |

Si usaste la versión anterior de este repositorio, el instalador la quita (los servicios con `rtcwake`, la regla de udev
y los ajustes de EDID, GDM y GRUB). Si compilaste su módulo i915, te dice cómo volver al de Ubuntu.

## Desinstalar

```bash
bash uninstall.sh
```

Reinicia al terminar. **Si la pantalla sigue negra después de instalar**, usa un monitor externo o SSH para ejecutarlo.
También puedes pulsar Esc al arrancar, abrir las opciones avanzadas de GRUB y elegir una entrada de *recovery mode*:
esas entradas no usan el arreglo.

## Cómo funciona

**Pantalla negra.** En este equipo, cuando Linux apaga o resetea el panel, ya no vuelve hasta una suspensión real (S3).
Los pasos para hacerlo vienen de una tabla de la BIOS llamada VBT. El instalador lee la VBT *de tu propio equipo*, quita
los pasos que apagan, duermen, resetean y cortan la energía del panel, guarda el resultado en
`/lib/firmware/p8-panel/vbt.bin` y le indica al driver que lo use con `i915.vbt_firmware=p8-panel/vbt.bin`.
La BIOS no se modifica.

**Rotación (GNOME).** Son tres piezas:

- `intel_hid enable_sw_tablet_mode=1`, para que la bisagra avise del modo tableta.
- `video=DSI-1:panel_orientation=right_side_up`, porque el panel está montado de lado.
- Un pequeño ayudante que endereza la pantalla al volver a modo portátil, porque GNOME regresa a la posición de fábrica
  del panel y no a la tuya. También actúa en la pantalla de inicio de sesión.

Lo que se midió y lo que no sirvió está en [docs/investigation.md](docs/investigation.md) (en inglés).

## Límites conocidos

- El panel conserva la energía con la pantalla apagada. Puede gastar más batería; no se ha medido.
- El arreglo no se ha probado con kernels distintos del 7.3.0-23.
- Con el disco cifrado, i915 suele cargarse desde el initramfs, donde quizá no encuentre la VBT modificada. No se ha
  probado; el instalador avisa.
- `i915.vbt_firmware` es una opción de depuración, así que el kernel se marca como "tainted". No se ha probado con
  Secure Boot.
- Si enciendes el equipo ya plegado, no se detecta el modo tableta hasta que muevas la bisagra.
- Después de actualizar la BIOS, desinstala, reinicia y vuelve a instalar para que se use la VBT nueva.

## Otros equipos

El instalador se detiene si no reconoce el panel. Para ayudar, abre un issue con la salida de este comando, que no
cambia nada y no incluye números de serie, direcciones MAC ni identificadores de disco:

```bash
sudo bash diagnose.sh
```

Ejecútalo antes de instalar, para que pueda leer la huella original del panel. Si quieres probar de todos modos, ten
a mano un monitor externo o SSH y usa `bash install.sh --screen-only --untested-panel`. Cuenta el resultado, sea bueno
o malo.

Para adaptar el arreglo a otro panel o comprobar tus propios cambios, sigue la guía de [tests/](tests/README.es.md).

## ¿Funciona la aceleración gráfica?

Este arreglo no la toca. Compruébala con `glxinfo -B` (paquete `mesa-utils`): el renderer debe ser
`Mesa Intel(R) Graphics (ADL-N)`. Si dice `llvmpipe`, los gráficos se calculan por software; lo habitual es que se haya
arrancado con `nomodeset`, que mucha gente añade para tener imagen en este equipo. Quítalo cuando instales el arreglo.

## Créditos

- Investigación y arreglo: [dascenci](https://github.com/dascenci), con ayuda de Claude Code.
- **tarxvf** llegó por su cuenta a un diagnóstico muy parecido y escribió parches para el driver i915 (agosto de 2026).
  Ver [la comparación](docs/investigation.md#kernel-patches-by-tarxvf).
- Bug del driver: [drm/i915 #9063](https://gitlab.freedesktop.org/drm/i915/kernel/-/work_items/9063).

[Licencia MIT](LICENSE).
