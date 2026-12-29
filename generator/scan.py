"""Ubah PDF rapi menjadi tiruan hasil scan: halaman berupa gambar, tanpa lapisan teks."""

import random
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageFilter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

DPI = 150
# Gradasi 256x256: 255 (terang) di satu sisi, 195 (berbayang) di sisi lain.
BAYANGAN = Image.linear_gradient("L").point(lambda v: 255 - v * 60 // 255)


def _rusak(halaman: Image.Image, rng: random.Random) -> BytesIO:
    """Miringkan, buramkan, beri bayangan dan bintik, lalu simpan sebagai JPEG."""
    gambar = halaman.convert("L").rotate(
        rng.uniform(-2.5, 2.5), resample=Image.Resampling.BICUBIC, fillcolor=235
    )
    gambar = gambar.filter(ImageFilter.GaussianBlur(rng.uniform(0.5, 0.9)))
    bayangan = BAYANGAN.rotate(rng.choice((0, 90, 180, 270))).resize(gambar.size)
    gambar = ImageChops.multiply(gambar, bayangan)
    bintik = Image.frombytes("L", gambar.size, rng.randbytes(gambar.width * gambar.height))
    gambar = Image.blend(gambar, bintik, 0.08)
    keluaran = BytesIO()
    gambar.save(keluaran, "JPEG", quality=rng.randint(40, 60))
    keluaran.seek(0)
    return keluaran


def jadikan_scan(path: Path, rng: random.Random) -> None:
    """Timpa PDF di path dengan versi scan. Hasil sama untuk rng yang sama."""
    sumber = pdfium.PdfDocument(path.read_bytes())
    kanvas = Canvas(str(path), invariant=1)
    for halaman in sumber:
        lebar, tinggi = halaman.get_size()
        gambar = halaman.render(scale=DPI / 72).to_pil()
        kanvas.setPageSize((lebar, tinggi))
        kanvas.drawImage(ImageReader(_rusak(gambar, rng)), 0, 0, lebar, tinggi)
        kanvas.showPage()
    sumber.close()
    kanvas.save()
