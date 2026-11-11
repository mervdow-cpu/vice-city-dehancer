# Optimizador de archivos de GTA Vice City

[English](README.md) · [Português](LEIA-ME.md) · [Español](README.es.md)

Genera un paquete más ligero a partir de tu propia instalación de GTA Vice City clásico para PC. El programa guarda los resultados en una carpeta nueva y conserva la instalación original.

## Requisitos y uso

Necesitas Python 3, Pillow 12.3 o posterior con compatibilidad con DDS y FFmpeg con el codificador `libmp3lame` para procesar el audio.

Desde la carpeta que contiene `otimizar.py`, ejecuta el siguiente comando con tus propias rutas. La carpeta de salida debe ser nueva y su carpeta superior ya debe existir.

```sh
python -m pip install "Pillow>=12.3"
python otimizar.py "/ruta/a/GTA Vice City" "./archivos-optimizados"
```

Con el juego cerrado, copia el contenido de la carpeta de salida sobre una segunda copia del juego. Sustituye juntos `models/gta3.img` y `models/gta3.dir`. Haz lo mismo con `Audio/sfx.RAW` y `Audio/sfx.SDT`.

## Perfil predeterminado

- **Texturas** — Limita el lado más largo a 32 píxeles y genera mipmaps hasta 1×1. El radar, los iconos de las armas, las cinemáticas y los personajes de la historia identificados conservan sus texturas originales.
- **Música y diálogos** — Codifica MP3 y ADF a 48 kb/s y WAV en IMA ADPCM a un máximo de 11.025 Hz. El programa conserva el archivo de origen si la conversión genera un archivo de tamaño igual o mayor.
- **Efectos de sonido** — Mantiene el PCM de 16 bits y limita los efectos remuestreados a 11.025 Hz, ajustando los puntos de repetición. Las muestras seleccionadas de motores de coches y motos, `CarRev.wav` y `BikeRev.wav` conservan el audio original.
- **Vídeos de introducción** — Codifica el audio en MP2 a 64 kb/s y copia la pista de vídeo.

Usa `--mode textures` para procesar solo las texturas, `--mode audio` para procesar solo el audio o `--texture-size 16` para reducir aún más la resolución. Ejecuta `python otimizar.py --help` para consultar todas las opciones.

De forma predeterminada, el banco de efectos conserva las posiciones originales de las muestras y el tamaño lógico del archivo. La opción `--compact-sfx` elimina los espacios vacíos y recalcula esas posiciones. Prueba esta opción en el motor de destino antes de usarla.
