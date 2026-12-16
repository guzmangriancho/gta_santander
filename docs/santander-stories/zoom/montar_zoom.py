#!/usr/bin/env python3
"""Reproduce el zoom v3 desde los siete PNG de captura. Requiere FFmpeg.

El montaje de salida usa cortes entre encuadres. El efecto de los seis primeros
fotogramas se hace dentro de cada plano, sin superponer el plano anterior.
"""
import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

FPS = 30
DESCENSO = [("k1",40), ("k2",28), ("k3",28), ("k4",31), ("L0",46)]
TIEMPOS_SALTO = ["1.10", "1.55", "2.00", "2.55"]
LLEGADA = [("L6",48,"1.03+0.06*on/48"), ("L3",48,"1.09-0.04*on/48")]
SALIDA = [("k4",24), ("k3",21), ("k2",21), ("k1",51)]
COLOR = "eq=contrast=1.04:saturation=1.06:brightness=-0.03,vignette=PI/5"
ENCODE = ["-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fotogramas", type=Path)
    p.add_argument("salida", type=Path)
    p.add_argument("--vertical", action="store_true", help="2160x3840 de trabajo, 1080x1920 de salida")
    p.add_argument("--tramo", choices=("completo", "entrada", "salida"), default="completo")
    args = p.parse_args()
    names = {"k1","k2","k3","k4"} if args.tramo == "salida" else {n for n,_ in DESCENSO}
    if args.tramo == "completo":
        names |= {n for n,*_ in LLEGADA}
    for name in sorted(names):
        if not (args.fotogramas / f"{name}.png").is_file():
            p.error(f"Falta {name}.png en {args.fotogramas}")
    if args.salida.exists():
        p.error("La salida ya existe; elige otro nombre.")
    hi, size = ("2160:3840", "1080x1920") if args.vertical else ("2560:1440", "1280x720")

    with TemporaryDirectory(prefix="santander-zoom-") as tmp:
        def ff(*cmd):
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", *map(str,cmd)], cwd=tmp, check=True)

        def plank(name, count, z, output, blur=False):
            effect = ",gblur=sigma=9:enable='lt(n,3)'" if blur else ""
            vf = (f"scale={hi},zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                  f"d={count}:s={size}:fps={FPS}{effect},setsar=1")
            ff("-i", (args.fotogramas / f"{name}.png").resolve(), "-vf", vf, *ENCODE, output)

        paths = []
        if args.tramo != "salida":
            in_paths = [f"in{i}.mp4" for i in range(len(DESCENSO))]
            for (name,count), output in zip(DESCENSO, in_paths):
                plank(name,count,f"1+0.06*on/{count}",output)
            chain = ";".join(
                f"{['[0:v]', '[a]', '[b]', '[c]'][i]}[{i+1}:v]xfade=transition=zoomin:duration=0.25:offset={t}[{'abcd'[i]}]"
                for i,t in enumerate(TIEMPOS_SALTO)
            )
            ff(*(arg for f in in_paths for arg in ("-i",f)), "-filter_complex", chain, "-map", "[d]", *ENCODE, "bajada.mp4")
            if args.tramo == "entrada":
                paths.append("bajada.mp4")
            else:
                for i,(name,count,z) in enumerate(LLEGADA,1):
                    plank(name,count,z,f"m{i}.mp4")
                ff("-i", "bajada.mp4", "-i", "m1.mp4", "-i", "m2.mp4", "-filter_complex",
                   "[0:v][1:v]xfade=transition=fade:duration=0.2:offset=3.25[a];[a][2:v]xfade=transition=fade:duration=0.2:offset=4.65[b]",
                   "-map", "[b]", "-t", "6.1", *ENCODE, "llegada.mp4")
                paths.append("llegada.mp4")
        if args.tramo != "entrada":
            for name, count in SALIDA:
                output = f"subida-{name}.mp4"
                plank(name,count,f"if(lt(on,6),1.4-0.37*on/6,1.03-0.03*(on-6)/{count})",output,True)
                paths.append(output)
        (Path(tmp)/"lista.txt").write_text("".join(f"file {name}\n" for name in paths), encoding="utf-8")
        bookends = ",fade=t=in:d=0.25,fade=t=out:st=9.65:d=0.35" if args.tramo == "completo" else ""
        limit = ["-t", "10"] if args.tramo == "completo" else []
        ff("-f", "concat", "-safe", "0", "-i", "lista.txt", "-vf", f"{COLOR}{bookends},format=yuv420p",
           *limit, "-r", FPS, "-c:v", "libx264", "-crf", "26", "-preset", "slow", "-movflags", "+faststart", args.salida.resolve())


if __name__ == "__main__":
    main()
