# GTA Vice City Asset Optimizer

[English](README.md) · [Português](LEIA-ME.md) · [Español](README.es.md)

Build a smaller asset pack from your own installation of the classic PC version of GTA Vice City. The script writes its output to a new directory and leaves the source installation intact.

## Requirements and usage

You need Python 3, Pillow 12.3 or later with DDS support, and FFmpeg with the `libmp3lame` encoder for audio processing.

From the directory containing `otimizar.py`, run the following command with your own paths. The output directory must be new and its parent directory must already exist.

```sh
python -m pip install "Pillow>=12.3"
python otimizar.py "/path/to/GTA Vice City" "./optimized-assets"
```

Copy the output into a separate copy of the game while it is closed. Replace `models/gta3.img` and `models/gta3.dir` together. Do the same for `Audio/sfx.RAW` and `Audio/sfx.SDT`.

## Default profile

- **Textures** — Limits the longest side to 32 pixels and generates mipmaps down to 1×1. The radar, weapon icons, cutscenes, and identified story characters retain their original textures.
- **Music and dialogue** — Encodes MP3 and ADF at 48 kb/s and WAV as IMA ADPCM at up to 11,025 Hz. The script keeps the source file if conversion produces a file of equal or greater size.
- **Sound effects** — Keeps 16-bit PCM and caps resampled effects at 11,025 Hz, adjusting loop points. The selected car and motorcycle engine samples, `CarRev.wav`, and `BikeRev.wav` retain their original audio.
- **Intro videos** — Encodes audio as MP2 at 64 kb/s and copies the video track.

Use `--mode textures` for textures only, `--mode audio` for audio only, or `--texture-size 16` for a lower texture limit. Run `python otimizar.py --help` for all options.

The default sound bank retains its original offsets and logical size. The optional `--compact-sfx` removes gaps and recalculates the offsets. Test that option on the target engine before use.
