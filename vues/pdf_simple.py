"""Petit generateur de PDF (une page de texte), sans bibliotheque externe."""
import textwrap


def pdf(titre, lignes):
    def t(x):
        x = x.encode("cp1252", "replace").decode("cp1252")
        return x.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    contenu = [f"BT /F1 18 Tf 50 790 Td ({t(titre)}) Tj ET"]
    y = 750
    for ligne in lignes:
        for morceau in textwrap.wrap(ligne, 85) or [""]:
            if y < 40:
                break
            contenu.append(f"BT /F1 11 Tf 50 {y} Td ({t(morceau)}) Tj ET")
            y -= 18
    flux = "\n".join(contenu).encode("cp1252")
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
              b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
              b"<< /Length %d >>\nstream\n%s\nendstream" % (len(flux), flux)]
    sortie, positions = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objets, 1):
        positions.append(len(sortie))
        sortie += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(sortie)
    sortie += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
    sortie += b"".join(b"%010d 00000 n \n" % p for p in positions)
    sortie += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objets) + 1, xref)
    return bytes(sortie)
