#!/usr/bin/env python3
"""Hook-Bild für Probe-Reels: ein 6-Sekunden-Clip, darauf der Hook auf einer Papierplatte und darunter
der Aha-Satz des Tages (kleiner, Montserrat). Der Hook macht neugierig, der Aha-Satz sagt, worum es geht.

Diese Datei gibt es zweimal, identisch: hier und in bbh-medien/scripts/hookbild.py (dort rendert GitHub kurz vor dem
Posten). Bei Änderungen beide anpassen.

  python3 hookbild.py <clip.mp4> "<hook mit *kursivem* wort>" <ausgang.mp4> [--aha "<satz>"] [--pos oben|unten] [--fonts <ordner>]
  python3 hookbild.py --bild "<hook>" <ausgang.png> [--aha "<satz>"] [--pos oben|unten]   nur die Ebene (zum Ansehen)

Stil (strategie/design-system.md, Videostil): Papierplatten statt Glaskacheln, Hook in Cormorant Garamond (Tinte, ein
kursives Wort in Bordeaux), Aha-Satz in Montserrat, kein Verlauf, kein Glow. Text nie über dem Gesicht: Position kommt
aus dem Clip-Katalog.
"""
import pathlib, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

B, H = 1080, 1920
PAPIER, TINTE, BORDEAUX = (247, 242, 232), (60, 40, 42), (90, 46, 50)
GROESSE, ZEILE, BREITE_MAX = 76, 1.14, 860   # kurze Hooks (3 bis 7 Wörter), größer gesetzt
AHA_GROESSE, AHA_ZEILE, AHA_BREITE = 42, 1.34, 840
PAD_X, PAD_Y, AHA_PAD_Y, ABSTAND = 52, 34, 26, 22
OBEN_Y, UNTEN_ABSTAND = 300, 520          # oben: unter der Instagram-Leiste; unten: über Caption und Knöpfen
DAUER, AHA_AB = 6.0, 0.0   # seit 18.11.2026: Text steht ab dem ersten Bild (Beas Wunsch)


def fonts_ordner(arg=None):
    if arg:
        return pathlib.Path(arg)
    hier = pathlib.Path(__file__).resolve()
    for kandidat in (hier.parents[2] / "vorlagen/fonts/ttf", hier.parents[1] / "fonts"):
        if kandidat.exists():
            return kandidat
    raise SystemExit("Fonts nicht gefunden")


def woerter(text):
    """'Warum du *abends* hellwach bist' -> [(wort, kursiv, kleben), ...]"""
    aus, vorher = [], " "
    for i, teil in enumerate(text.split("*")):
        kursiv = i % 2 == 1
        for j, w in enumerate(teil.split()):
            # „*müde*,“ -> Komma ohne Leerzeichen; „abends *müde*“ -> mit Leerzeichen
            kleben = j == 0 and bool(aus) and not teil[:1].isspace() and not vorher[-1:].isspace()
            aus.append((w, kursiv, kleben))
        if teil:
            vorher = teil
    return aus


def umbrechen(text, normal, kursiv, breite_max):
    leer = normal.getlength(" ")
    zeilen, zeile, breite = [], [], 0
    for w, k, kleben in woerter(text):
        wb = (kursiv if k else normal).getlength(w)
        abstand = 0 if kleben else leer
        if zeile and breite + abstand + wb > breite_max:
            if kleben:                                    # Satzzeichen nie allein in die neue Zeile
                vw, vk, vb, _ = zeile.pop(); breite -= vb + (zeile and leer or 0)
                zeilen.append((zeile, breite)); zeile, breite = [(vw, vk, vb, False)], vb
            else:
                zeilen.append((zeile, breite)); zeile, breite = [], 0
                abstand = 0
        breite += (abstand if zeile else 0) + wb
        zeile.append((w, k, wb, kleben and bool(zeile)))
    if zeile:
        zeilen.append((zeile, breite))
    return zeilen, leer


def platte(bild, x0, y0, pb, ph):
    schatten = Image.new("RGBA", (B, H), (0, 0, 0, 0))
    ImageDraw.Draw(schatten).rectangle([x0 + 4, y0 + 10, x0 + pb + 4, y0 + ph + 10], fill=(20, 14, 14, 46))
    bild = Image.alpha_composite(bild, schatten.filter(ImageFilter.GaussianBlur(14)))
    ImageDraw.Draw(bild).rectangle([x0, y0, x0 + pb, y0 + ph], fill=PAPIER + (244,))
    return bild


def text_setzen(bild, zeilen, leer, y, zh, normal, kursiv, farbe_n, farbe_k, versatz, links=None):
    d = ImageDraw.Draw(bild)
    for zeile, b in zeilen:
        x = links if links is not None else (B - b) / 2
        for n, (w, k, wb, kleben) in enumerate(zeile):
            if n and not kleben:
                x += leer
            d.text((x, y + zh * versatz), w, font=kursiv if k else normal, fill=(farbe_k if k else farbe_n) + (255,))
            x += wb
        y += zh


def ebenen(text, aha="", pos="oben", fonts=None):
    """Gibt (Hook-Ebene, Aha-Ebene oder None) als RGBA-Bilder 1080 × 1920 zurück, gemeinsam gesetzt."""
    f = fonts_ordner(fonts)
    normal = ImageFont.truetype(str(f / "cormorant-garamond-latin-500-normal.ttf"), GROESSE)
    kursiv = ImageFont.truetype(str(f / "cormorant-garamond-latin-500-italic.ttf"), GROESSE)
    zeilen, leer = umbrechen(text, normal, kursiv, BREITE_MAX)
    zh = int(GROESSE * ZEILE)
    pb = int(max(b for _, b in zeilen)) + 2 * PAD_X
    ph = zh * len(zeilen) + 2 * PAD_Y
    a_zeilen, a_ph, a_pb = [], 0, 0
    liste = "\n" in aha     # seit 8.12.2026 (Formattest Liste, Bea): zweiter Text als Liste, eine Zeile pro Punkt, linksbündig
    if aha:
        mfont = f / "montserrat-latin-400-normal.ttf"
        a_n = ImageFont.truetype(str(mfont), AHA_GROESSE)
        if liste:
            a_zeilen = []
            for absatz in aha.replace("*", "").split("\n"):
                if absatz.strip():
                    z, a_leer = umbrechen(absatz, a_n, a_n, AHA_BREITE)
                    a_zeilen += z
        else:
            a_zeilen, a_leer = umbrechen(aha.replace("*", ""), a_n, a_n, AHA_BREITE)
        a_zh = int(AHA_GROESSE * AHA_ZEILE)
        a_pb = int(max(b for _, b in a_zeilen)) + 2 * PAD_X
        a_ph = a_zh * len(a_zeilen) + 2 * AHA_PAD_Y
    gesamt = ph + (ABSTAND + a_ph if aha else 0)
    # seit 18.11.2026 (Beas Regel): immer mittig in der Safe Zone, egal was in pos steht
    y0 = (H - gesamt) // 2 - 40
    hook = platte(Image.new("RGBA", (B, H), (0, 0, 0, 0)), (B - pb) // 2, y0, pb, ph)
    text_setzen(hook, zeilen, leer, y0 + PAD_Y, zh, normal, kursiv, TINTE, BORDEAUX, 0.08)
    if not aha:
        return hook, None
    ay = y0 + ph + ABSTAND
    ahabild = platte(Image.new("RGBA", (B, H), (0, 0, 0, 0)), (B - a_pb) // 2, ay, a_pb, a_ph)
    text_setzen(ahabild, a_zeilen, a_leer, ay + AHA_PAD_Y, a_zh, a_n, a_n, TINTE, TINTE, 0.12,
                links=(B - a_pb) // 2 + PAD_X if liste else None)
    return hook, ahabild


def ebene(text, pos="oben", fonts=None, aha=""):
    """Beide Ebenen übereinander (Endzustand), zum Ansehen."""
    hook, ahabild = ebenen(text, aha, pos, fonts)
    return Image.alpha_composite(hook, ahabild) if ahabild else hook


def einzelplatte(text, fonts=None):
    """Eine einzelne Platte (Montserrat, wie der zweite Text), mittig, für Folge-Platten im Formattest."""
    f = fonts_ordner(fonts)
    a_n = ImageFont.truetype(str(f / "montserrat-latin-400-normal.ttf"), AHA_GROESSE)
    zeilen, leer = umbrechen(text.replace("*", ""), a_n, a_n, AHA_BREITE)
    zh = int(AHA_GROESSE * AHA_ZEILE)
    pb = int(max(b for _, b in zeilen)) + 2 * PAD_X
    ph = zh * len(zeilen) + 2 * AHA_PAD_Y
    y0 = (H - ph) // 2 - 40
    bild = platte(Image.new("RGBA", (B, H), (0, 0, 0, 0)), (B - pb) // 2, y0, pb, ph)
    text_setzen(bild, zeilen, leer, y0 + AHA_PAD_Y, zh, a_n, a_n, TINTE, TINTE, 0.12)
    return bild


def rendern(clip, text, aus, pos="oben", fonts=None, aha="", musik=None, musik_start=0.0,
            dauer=DAUER, aha_ab=AHA_AB, folge=None, stimme=None, stimme_start=0.0, stimme_dauer=None):
    """Seit 2.12.2026 (Formattest, Beas Entscheidung):
    dauer      6, 9 (Liste) oder 12 Sekunden. Längere Reels spielen den 6-Sekunden-Clip in halber Geschwindigkeit (ruhig, keine Schleife).
    aha_ab     ab welcher Sekunde der zweite Text erscheint (0 = sofort; 2 = erst Hook allein, dann zweiter Text dazu).
    folge      [[ab, text], ...]: ab Sekunde `ab` ersetzt eine einzelne Platte Hook und zweiten Text (z. B. der Schritt).
    stimme     Off-Stimme (Beas Sprachmemo), Ausschnitt ab stimme_start, Länge stimme_dauer; ersetzt Musik und Stille.
    """
    dauer = float(dauer or DAUER)
    folge = [(float(ab), txt) for ab, txt in (folge or []) if txt]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        hook, ahabild = ebenen(text, aha, pos, fonts)
        ende_hook = folge[0][0] if folge else dauer
        ebenen_liste = [(hook, 0.0, ende_hook)]
        if ahabild:
            ebenen_liste.append((ahabild, float(aha_ab or 0), ende_hook))
        for i, (ab, txt) in enumerate(folge):
            bis = folge[i + 1][0] if i + 1 < len(folge) else dauer
            ebenen_liste.append((einzelplatte(txt, fonts), ab, bis))
        eingaben, filt, vorher = [], [], "0:v"
        if dauer > DAUER + 0.01:
            filt.append(f"[0:v]setpts=PTS*{dauer / DAUER:.4f},fps=30[v0]")
            vorher = "v0"
        for n, (bild, ab, bis) in enumerate(ebenen_liste, start=1):
            pfad = tmp / f"e{n}.png"
            bild.save(pfad)
            eingaben += ["-loop", "1", "-framerate", "30", "-i", str(pfad)]
            zeit = "" if (ab <= 0 and bis >= dauer) else f":enable='between(t,{ab:.2f},{bis:.2f})'"
            filt.append(f"[{n}]format=rgba[o{n}];[{vorher}][o{n}]overlay=0:0:shortest=1{zeit}[v{n}]")
            vorher = f"v{n}"
        filt.append(f"[{vorher}]format=yuv420p[v]")
        ton_index = len(ebenen_liste) + 1
        if stimme:
            sd = float(stimme_dauer) if stimme_dauer else dauer
            eingaben += ["-ss", f"{float(stimme_start):.2f}", "-t", f"{min(sd, dauer):.2f}", "-i", str(stimme)]
            filt.append(f"[{ton_index}:a]aformat=channel_layouts=stereo,aresample=48000,highpass=f=80,"
                        f"loudnorm=I=-16:TP=-1.5,adelay=250|250,apad,atrim=0:{dauer:.2f},afade=t=out:st={dauer - 0.4:.2f}:d=0.4[a]")
            ton = "[a]"
        elif musik:
            # Musik (30.11.2026), seit 2.12.2026 ausgesetzt, solange automatisch gepostet wird (Bea). Nur mit Titeln in LIZENZEN.md.
            eingaben += ["-ss", f"{musik_start:.2f}", "-t", str(dauer), "-i", str(musik)]
            filt.append(f"[{ton_index}:a]aformat=channel_layouts=stereo,aresample=48000,loudnorm=I=-18:TP=-1.5,"
                        f"afade=t=in:d=0.3,afade=t=out:st={dauer - 0.6}:d=0.6[a]")
            ton = "[a]"
        else:
            # stille Tonspur, damit Instagram eine Tonspur hat
            eingaben += ["-f", "lavfi", "-t", str(dauer), "-i", "anullsrc=r=48000:cl=stereo"]
            ton = f"{ton_index}:a"
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(clip), *eingaben, "-filter_complex", ";".join(filt),
               "-map", "[v]", "-map", ton, "-c:a", "aac", "-b:a", "128k",
               "-t", f"{dauer:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-r", "30",
               "-movflags", "+faststart", str(aus)]
        subprocess.run(cmd, check=True)
    return aus


def main(a):
    def opt(name, standard=""):
        return a[a.index(name) + 1] if name in a else standard
    pos, fonts, aha = opt("--pos", "oben"), opt("--fonts", None), opt("--aha")
    rest = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--pos", "--fonts", "--aha"))]
    if "--bild" in a:
        ebene(rest[0], pos, fonts, aha).save(rest[1]); return
    rendern(rest[0], rest[1], rest[2], pos, fonts, aha)


if __name__ == "__main__":
    main(sys.argv[1:])
