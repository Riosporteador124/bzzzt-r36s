<h1 align="center">Bzzzt</h1>
<p align="center"><strong>Port por Dani · R36S y R36S Max</strong><br>PC · R2 · FPS pendientes</p>
<p align="center">
  <a href="https://github.com/Riosporteador124/bzzzt-r36s/releases/tag/r36s-2026-12-28"><img src="portada.webp" width="620" alt="Dani · Bzzzt! · R36S Port"></a>
</p>
<p align="center">
  <a href="https://github.com/Riosporteador124/bzzzt-r36s/releases/download/r36s-2026-12-28/bzzzt-r36s.zip"><img src="https://img.shields.io/badge/Descargar_port-ZIP-c81f35?style=for-the-badge" alt="Descargar port en ZIP"></a>
  <a href="https://riosporteador124.github.io/ports-by-dani/#ports"><img src="https://img.shields.io/badge/Ports_by_Dani-Catálogo-24292f?style=for-the-badge" alt="Catálogo de Ports by Dani"></a>
</p>
<p align="center"><a href="#instalación">Instalación</a> · <a href="#controles">Controles</a> · <a href="#ayuda">Ayuda</a> · <a href="https://github.com/Riosporteador124/bzzzt-r36s/releases/tag/r36s-2026-12-28">Ver release</a></p>

**Sistemas compatibles según Dani** · dArkOSClone · ArkOSClone · dArkOSRE · dArkOSEN · DavOS

ZIP · 150,6 MiB · [SHA-256](SHA256SUMS.txt)

**[Comprar Bzzzt en Steam](https://store.steampowered.com/app/1293170/)** · Necesitas los archivos de tu propia copia de Windows. Comprueba la versión antes de instalar. El port se distribuye sin el juego comercial.

> **Guarda los originales fuera de `gamedata/` y respalda tus partidas.** Tanto en Windows como en consola, el preparador elimina las copias utilizadas después de verificar la instalación. Si falla o se cancela, conserva los archivos para reanudar. Consulta `reports/source-cleanup.json` en la carpeta del port.

[Rendimiento](#rendimiento) · [Código](src/) · [Licencias](#licencias)

| Requisito | Detalle |
|---|---|
| Juego | Windows x64 · Unity 2021.3.34f1 con Mono |
| Consola | Linux AArch64 con ejecución ARMv7, OpenGL ES 3 y texturas ASTC |
| Espacio adicional | 2 GiB como mínimo además de la copia original |
| Partidas | `bzzzt/saves/state/external/` |

PortCompat contempla **DavOS**, ArkOSClone, dArkOSClone, dArkOS RE y dArkOS EN. La compatibilidad depende del kernel y del controlador gráfico. Falta validar esta entrega en todos los equipos. El perfil privado de Mali-G31 r13p0 se activa en equipos RK3326 compatibles. Los demás utilizan los gráficos del firmware.

## Instalación

1. Extrae `bzzzt-r36s.zip` en `ports/`. Deja `Bzzzt.sh` y `bzzzt/` al mismo nivel.
2. Copia las dos carpetas de Windows indicadas abajo dentro de `ports/bzzzt/gamedata/`. Conserva sus nombres y evita una carpeta intermedia.
3. **En consola**, abre Bzzzt desde Ports y espera a que termine la preparación. **En Windows x64**, ejecuta `bzzzt/Preparar en Windows.cmd` y copia la carpeta resultante con `game/` y el lanzador a Ports.
4. Si cancelas con Select + Start, vuelve a abrir el port para aprovechar los pasos terminados. Los siguientes arranques reutilizan la instalación.

| Carpeta original | Ruta que debe existir |
|---|---|
| `Bzzzt_Data/` completa | `gamedata/Bzzzt_Data/Managed/Assembly-CSharp.dll` |
| `MonoBleedingEdge/etc/` | `gamedata/MonoBleedingEdge/etc/mono/` |

### Sin conexión

La primera preparación obtiene los componentes oficiales por Internet. Para hacerla sin red, coloca los dos instaladores en `gamedata/` antes de empezar.

- `UnitySetup-Android-Support-for-Editor-2021.3.34f1.exe`
- `UnitySetup64-2021.3.34f1.exe`

## Controles

| Control | Acción |
|---|---|
| Cruceta o stick izquierdo | Control de dirección. El port presenta un mando Xbox 360 al juego mediante InControl. |
| Start | Pausa |
| R3 · pulsar el stick derecho | Mostrar u ocultar los FPS. El contador empieza oculto. |
| Select + Start | Cancelar la preparación o salir de la partida. Guarda antes de salir. |

## Rendimiento

R2 ajusta gráficos, entrada y guardado local. Tras la preparación, el arranque puede tardar hasta 30 segundos. El [código del mando](src/bzzzt/source/BzzztPad.cs) fija un objetivo de 60 FPS. Usa R3 para consultar la tasa real.

Los parches R2 se comprobaron con recursos de desarrollo. Sigue pendiente validar una instalación completa desde los originales de PC.

## Ayuda

- **Datos rechazados** · Verifica la versión en `VERSION REQUERIDA.txt` y la estructura de carpetas. Comprueba que también exista `Bzzzt_Data/Managed/InControl.dll`.
- **Error de preparación** · Consulta `reports/instalacion.log` y el espacio libre.
- **Regreso al menú** · Antes de reabrir, guarda `log.txt` y `reports/ports.log` si existen. [Informa del fallo](https://github.com/Riosporteador124/bzzzt-r36s/issues) con modelo, firmware y pasos para reproducirlo. Omite datos personales y archivos comerciales.
- **Actualización** · Cierra el juego y respalda toda la carpeta `bzzzt/saves/`. Conserva esa carpeta al actualizar.

## Código del port

[Lanzador](src/Bzzzt.sh) · [Preparador](src/bzzzt/preparar.py) · [Limpieza](src/bzzzt/cleanup_sources.py) · [PortCompat](src/bzzzt/compat/portcompat.sh)

En [src/](src/) se pueden consultar los scripts y una selección de fuentes. Para jugar descarga el ZIP del port en Releases, que incluye los binarios y las bibliotecas.

## Contribuidores

- **[Dani](https://github.com/Riosporteador124)** · Autor de la adaptación.
- **ChatGPT y Gemini** · Herramientas de IA de apoyo al proyecto PortsDani.

## Licencias

[Avisos originales de terceros](avisos/) · [PortMaster-Unity](avisos/PortMaster-Unity.txt) · [Mono.Cecil](avisos/Mono.Cecil.txt) · [ARM Mali](avisos/libMali.txt) · [Python](avisos/Python.txt)

Cada componente mantiene sus condiciones. El juego, sus recursos y las marcas pertenecen a sus respectivos titulares.
