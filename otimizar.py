#!/usr/bin/env python3
"""Build an asset overlay for the classic PC version of GTA Vice City."""
import argparse
from collections import Counter
from io import BytesIO
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from array import array

from PIL import Image

CHUNK = struct.Struct("<III")
ENTRY = struct.Struct("<II24s")
SAMPLE = struct.Struct("<IIiii")
SECTOR = 2048
XOR = bytes(i ^ 0x22 for i in range(256))
ENGINE_WAVS = {"carrev.wav", "bikerev.wav"}
# PC sound bank ranges for engine start, reverse, idle, and acceleration.
# Include nearby samples to cover vehicle variants.
ENGINE_SAMPLES = set(range(21, 27)) | set(range(266, 308)) | set(range(383, 470))


def unpack_chunk(data, offset=0):
    kind, length, version = CHUNK.unpack_from(data, offset)
    end = offset + CHUNK.size + length
    if end > len(data):
        raise ValueError("Chunk RenderWare truncado")
    return kind, version, data[offset + CHUNK.size:end], end


def chunk(kind, version, payload):
    return CHUNK.pack(kind, len(payload), version) + payload


def dimensions(width, height):
    while True:
        yield width, height
        if (width, height) == (1, 1):
            return
        width, height = max(1, width // 2), max(1, height // 2)


def dds_decode(data, size, compression):
    width, height = size
    header = struct.pack("<31I", 124, 0x81007, height, width, len(data), 0, 0,
                         *([0] * 11), 32, 4,
                         int.from_bytes(f"DXT{compression}".encode(), "little"),
                         0, 0, 0, 0, 0, 0x1000, 0, 0, 0, 0)
    with Image.open(BytesIO(b"DDS " + header + data)) as image:
        return image.convert("RGBA")


def dds_encode(image, compression):
    # The encoder uses complete blocks. Repeating the image avoids
    # adding black padding to mip levels smaller than four pixels.
    width, height = image.size
    padded = Image.new("RGBA", ((width + 3) & ~3, (height + 3) & ~3))
    for y in range(0, padded.height, height):
        for x in range(0, padded.width, width):
            padded.paste(image, (x, y))
    stream = BytesIO()
    padded.save(stream, format="DDS", pixel_format=f"DXT{compression}")
    return stream.getvalue()[128:]


def optimize_raster(data, cap, stats):
    header = bytearray(data[:88])
    if len(header) != 88 or struct.unpack_from("<I", header)[0] != 8:
        raise ValueError("Raster fora do formato D3D8")
    raster, alpha, width, height, depth, count, _, compression = (
        struct.unpack_from("<IIHHBBBB", header, 72)
    )
    if not width or not height or not count:
        raise ValueError("Raster sem dimensões ou níveis")
    sizes = list(dimensions(width, height))
    if count > len(sizes):
        raise ValueError("Quantidade inválida de mipmaps")
    palette_size = 1024 if raster & 0x2000 else 0
    if (compression, depth, palette_size) not in (
        (1, 16, 0), (3, 16, 0), (0, 8, 1024), (0, 32, 0)
    ):
        raise ValueError(f"Formato de raster desconhecido: {raster:#x}, {depth}, {compression}")

    levels = {}
    cursor = 88 + palette_size
    for size in sizes[:count]:
        length, = struct.unpack_from("<I", data, cursor)
        cursor += 4
        w, h = size
        expected = ((w + 3) // 4 * ((h + 3) // 4) * (8 if compression == 1 else 16)
                    if compression else w * h * (depth // 8))
        if length != expected:
            raise ValueError(f"Mipmap {size} tem {length} bytes, esperava {expected}")
        levels[size] = data[cursor:cursor + length]
        cursor += length
    if cursor != len(data):
        raise ValueError("Tamanho de raster inconsistente")

    target = [size for size in sizes if max(size) <= cap]
    # Convert DXT1 with binary transparency to DXT3 so the new mip
    # levels can retain the alpha values produced by filtering.
    output_compression = 3 if compression == 1 and alpha else compression
    if output_compression != compression:
        raster = (raster & ~0xF00) | 0x300
    output = []
    previous = None
    for size in sizes:
        raw = levels.get(size)
        if size not in target and size != sizes[0]:
            continue
        if raw is None or output_compression != compression:
            if raw is not None:
                image = dds_decode(raw, size, compression)
            else:
                image = previous.resize(size, Image.Resampling.NEAREST if palette_size
                                        else Image.Resampling.BOX)
            if size in target:
                raw = dds_encode(image, output_compression) if compression else image.tobytes()
        else:
            image = None

        if image is None and (size == sizes[0] or size in target):
            if compression:
                image = dds_decode(raw, size, compression)
            elif palette_size:
                image = Image.frombytes("L", size, raw)
            else:
                image = Image.frombytes("RGBA", size, raw)
        previous = image
        if size in target:
            output.append(raw)

    if len(target) > 1:
        raster = (raster & ~0x1000) | 0x8000
        if header[4] in (1, 2):
            header[4] = 3 if header[4] == 1 else 6
    else:
        raster &= ~0x9000
        header[4] = {3: 1, 4: 2, 5: 1, 6: 2}.get(header[4], header[4])
    struct.pack_into("<I", header, 72, raster)
    struct.pack_into("<HH", header, 80, *target[0])
    header[85] = len(target)
    header[87] = output_compression
    stats["texturas"] += 1
    stats["raster original"] += sum(map(len, levels.values()))
    stats["raster otimizado"] += sum(map(len, output))
    return bytes(header) + data[88:88 + palette_size] + b"".join(
        struct.pack("<I", len(level)) + level for level in output
    )


def optimize_txd(data, cap, stats):
    kind, version, payload, _ = unpack_chunk(data)
    if kind != 22:
        raise ValueError("Arquivo TXD inválido")
    result = bytearray()
    pos = 0
    while pos < len(payload):
        kind, child_version, body, pos = unpack_chunk(payload, pos)
        if kind == 21:
            native_kind, native_version, raster, end = unpack_chunk(body)
            if native_kind != 1:
                raise ValueError("Estrutura de textura inválida")
            body = chunk(1, native_version, optimize_raster(raster, cap, stats)) + body[end:]
        result.extend(chunk(kind, child_version, body))
    return chunk(22, version, result)


def textures(root, out, cap, stats):
    ide = (root / "data/default.ide").read_bytes().lower().splitlines()
    start = next(i for i, line in enumerate(ide) if line.strip() == b"weap")
    end = next(i for i in range(start + 1, len(ide)) if ide[i].strip() == b"end")
    weapons = {line.split(b",")[2].strip() + b".txd"
               for line in ide[start + 1:end] if re.match(rb"\s*\d+\s*,", line)}
    models = out / "models"
    models.mkdir()
    entries = (root / "models/gta3.dir").read_bytes()
    names = [name.split(b"\0", 1)[0].lower() for _, _, name in ENTRY.iter_unpack(entries)]
    # In this PC release, the cutscene TXDs occupy a dedicated range in the IMG.
    scene_start = names.index(b"airplan.txd")
    scene_end = names.index(b"telly.txd", scene_start) + 1
    scene_textures = set(names[scene_start:scene_end])
    story_characters = set(b"""
        bga bgb buddy burger c_worker chef colonel courier diaz fsfa kentpaul
        lawyer mba mbb psycho s_keep sam sgc spandxa spandxb stripa stripb
        stripc taxi_d wfycst
    """.split())
    with (root / "models/gta3.img").open("rb") as source, (
        models / "gta3.img"
    ).open("wb") as target, (models / "gta3.dir").open("wb") as directory:
        for offset, sectors, name in ENTRY.iter_unpack(entries):
            source.seek(offset * SECTOR)
            data = source.read(sectors * SECTOR)
            if len(data) != sectors * SECTOR:
                raise ValueError("Entrada IMG truncada")
            filename = name.split(b"\0", 1)[0].lower()
            if filename in weapons or re.fullmatch(rb"radar\d+\.txd", filename):
                stats["TXDs de radar e armas preservados"] += 1
            elif filename.endswith(b".txd") and (
                filename in scene_textures
                or filename[:-4] in story_characters
                or re.fullmatch(rb"(?:ig[^.]+|player\d*|play\d+)\.txd", filename)
            ):
                stats["TXDs da história preservados"] += 1
            elif filename.endswith(b".txd"):
                try:
                    data = optimize_txd(data, cap, stats)
                except (ValueError, struct.error, OSError) as error:
                    raise ValueError(f"{filename!r}: {error}") from error
            padding = -len(data) % SECTOR
            directory.write(ENTRY.pack(target.tell() // SECTOR,
                                       (len(data) + padding) // SECTOR, name))
            target.write(data)
            target.write(bytes(padding))


def xor_copy(source, target):
    with source.open("rb") as inp, target.open("wb") as out:
        for block in iter(lambda: inp.read(1024 * 1024), b""):
            out.write(block.translate(XOR))


def fix_wav_bitrate(path):
    # FFmpeg writes the encoder's nominal bitrate to the WAV header.
    # Calculate the actual byte rate from the IMA ADPCM blocks.
    with path.open("r+b") as wav:
        header = wav.read(40)
        if header[12:16] != b"fmt " or header[20:22] != b"\x11\x00":
            raise ValueError(f"Cabeçalho IMA ADPCM inesperado em {path}")
        rate, _, alignment, _, _, samples = struct.unpack_from("<IIHHHH", header, 24)
        wav.seek(28)
        wav.write(struct.pack("<I", round(rate * alignment / samples)))


def wav_rate(path):
    with path.open("rb") as wav:
        signature = wav.read(12)
        if signature[:4] == b"RIFF" and signature[8:] == b"WAVE":
            while descriptor := wav.read(8):
                kind, length = struct.unpack("<4sI", descriptor)
                if kind == b"fmt " and length >= 16:
                    return struct.unpack("<HHI", wav.read(8))[2]
                wav.seek(length + (length & 1), 1)
    raise ValueError(f"Cabeçalho WAV inválido em {path}")


def audio_file(source, target, args, scratch):
    if source.name.lower() in ENGINE_WAVS:
        shutil.copyfile(source, target)
        return
    ext = source.suffix.lower()
    inp, out = source, target
    if ext == ".adf":
        inp, out = scratch / "original.mp3", scratch / "novo.mp3"
        xor_copy(source, inp)
    if ext == ".wav":
        # Keep the original sample rate for clips already below the cap.
        rate = wav_rate(inp)
        options = ["-c:a", "adpcm_ima_wav", "-ar", str(min(rate, args.wav_hz)),
                   "-block_size", "256"]
    else:
        options = ["-c:a", "libmp3lame", "-b:a", f"{args.mp3_kbps}k",
                   "-id3v2_version", "0", "-write_xing", "0"]
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(inp),
                    "-map", "0:a:0", *options, str(out)], check=True)
    if ext == ".adf":
        xor_copy(out, target)
    if target.stat().st_size >= source.stat().st_size:
        shutil.copyfile(source, target)
    elif ext == ".wav":
        fix_wav_bitrate(target)


def sound_bank(source, target, cap, compact, stats):
    records = (source / "sfx.SDT").read_bytes()
    with (source / "sfx.RAW").open("rb") as raw, (
        target / "sfx.RAW"
    ).open("wb") as output, (target / "sfx.SDT").open("wb") as table:
        for index, (offset, length, rate, start, end) in enumerate(SAMPLE.iter_unpack(records)):
            raw.seek(offset)
            data = raw.read(length)
            if len(data) != length or length % 2 or rate <= 0:
                raise ValueError(f"Amostra inválida no byte {offset}")
            new_rate = rate if index in ENGINE_SAMPLES else min(rate, cap)
            if new_rate < rate and length >= 2:
                # Average PCM samples over each interval to reduce aliasing.
                pcm = array("h")
                pcm.frombytes(data)
                if sys.byteorder != "little":
                    pcm.byteswap()
                pcm = memoryview(pcm)
                reduced = bytearray()
                for left in range(0, len(pcm) * new_rate, rate):
                    first = left // new_rate
                    last = min(len(pcm), (left + rate) // new_rate)
                    group = pcm[first:max(first + 1, last)]
                    reduced.extend(struct.pack("<h", sum(group) // len(group)))
                data = reduced
                start = min(len(data) - 2, start // 2 * new_rate // rate * 2) if start >= 0 else start
                end = min(len(data) - 2, end // 2 * new_rate // rate * 2) if end >= 0 else end
            if not compact:
                output.seek(offset)
            table.write(SAMPLE.pack(output.tell(), len(data), new_rate, start, end))
            output.write(data)
            stats["PCM original"] += length
            stats["PCM otimizado"] += len(data)
        if not compact:
            raw.seek(0, 2)
            output.truncate(raw.tell())


def audio(root, out, args, stats, scratch):
    for folder in ("Audio", "mp3"):
        source = root / folder
        if not source.is_dir():
            continue
        target = out / folder
        target.mkdir()
        for path in sorted(source.iterdir()):
            if path.is_file() and path.suffix.lower() in {".wav", ".mp3", ".adf"}:
                optimized = target / path.name
                try:
                    audio_file(path, optimized, args, scratch)
                except subprocess.CalledProcessError as error:
                    raise RuntimeError(f"Falha ao converter {path}") from error
                stats["áudios individuais"] += 1
                stats["áudio original"] += path.stat().st_size
                stats["áudio otimizado"] += optimized.stat().st_size
                if stats["áudios individuais"] % 100 == 0:
                    print(f'{stats["áudios individuais"]} áudios processados.', flush=True)
        if folder == "Audio":
            sound_bank(source, target, args.sfx_hz, args.compact_sfx, stats)
    movie_audio(root, out, stats)


def movie_audio(root, out, stats):
    movies = sorted((root / "movies").glob("*.mpg"))
    if not movies:
        return
    target = out / "movies"
    target.mkdir()
    for source in movies:
        dest = target / source.name
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source),
            "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
            "-c:a", "mp2", "-b:a", "64k", str(dest)
        ], check=True)
        stats["vídeos com áudio reduzido"] += 1


def main():
    parser = argparse.ArgumentParser(description="Gera uma sobreposição de arquivos para GTA Vice City clássico de PC.")
    parser.add_argument("jogo", type=Path)
    parser.add_argument("saida", type=Path, help="diretório novo")
    parser.add_argument("--mode", choices=("all", "textures", "audio"), default="all",
                        help="select which assets to process (default: all)")
    parser.add_argument("--texture-size", type=int, choices=(16, 32, 64, 128), default=32,
                        help="maximum texture dimension in pixels (default: 32)")
    parser.add_argument("--mp3-kbps", type=int, choices=(32, 48, 64, 80, 96), default=48)
    parser.add_argument("--wav-hz", type=int, choices=(8000, 11025, 16000), default=11025)
    parser.add_argument("--sfx-hz", type=int, choices=(8000, 11025, 16000), default=11025)
    parser.add_argument("--compact-sfx", action="store_true",
                        help="recalculate sound bank offsets; test with the target engine")
    # Keep older commands working while showing only English options in help.
    parser.add_argument("--modo", dest="mode", choices=("all", "textures", "audio"),
                        type=lambda value: {"tudo": "all", "texturas": "textures"}.get(value, value),
                        help=argparse.SUPPRESS)
    parser.add_argument("--textura", dest="texture_size", type=int, choices=(16, 32, 64, 128),
                        help=argparse.SUPPRESS)
    parser.add_argument("--compactar-sfx", dest="compact_sfx", action="store_true",
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    root, out = args.jogo.resolve(), args.saida.resolve()
    if out.exists():
        parser.error("A pasta de saída já existe")
    if args.mode != "textures" and not shutil.which("ffmpeg"):
        parser.error("Instale FFmpeg")
    stats = Counter()
    with tempfile.TemporaryDirectory(prefix=".vice-city-", dir=out.parent) as temporary:
        scratch = Path(temporary)
        staging = scratch / "resultado"
        staging.mkdir()
        if args.mode != "audio":
            textures(root, staging, args.texture_size, stats)
            print("IMG e DIR processados.", flush=True)
        if args.mode != "textures":
            audio(root, staging, args, stats, scratch)
        staging.rename(out)
    for name, value in stats.items():
        print(f"{name}: {value:,}")
    print(out)


if __name__ == "__main__":
    main()
