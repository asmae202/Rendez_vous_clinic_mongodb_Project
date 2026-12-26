"""Petit generateur de PDF (une page de texte), sans bibliotheque externe."""
import textwrap


def pdf(titre, lignes):
    def t(x):
        x = x.encode("cp1252", "replace").decode("cp1252")
        return x.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    pages, y = [[f"BT /F1 18 Tf 50 790 Td ({t(titre)}) Tj ET"]], 750
    for ligne in lignes:
        for morceau in textwrap.wrap(ligne, 85) or [""]:
            if y < 40:
                pages.append([])
                y = 800
            pages[-1].append(f"BT /F1 11 Tf 50 {y} Td ({t(morceau)}) Tj ET")
            y -= 18
    enfants = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>",
              f"<< /Type /Pages /Kids [{enfants}] /Count {len(pages)} >>".encode(),
              b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    for i, contenu in enumerate(pages):
        flux = "\n".join(contenu).encode("cp1252")
        objets.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (5 + 2 * i))
        objets.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(flux), flux))
    sortie, positions = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objets, 1):
        positions.append(len(sortie))
        sortie += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(sortie)
    sortie += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
    sortie += b"".join(b"%010d 00000 n \n" % p for p in positions)
    sortie += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objets) + 1, xref)
    return bytes(sortie)


def excel(titre, lignes):
    from io import BytesIO

    from openpyxl import Workbook
    from openpyxl.styles import Font

    classeur = Workbook()
    f = classeur.active
    f.title = "Rapport"
    for ligne in [titre] + lignes:
        f.append(ligne.strip().split(" - ") if ligne != titre else [titre])
    for rangee in f.iter_rows():
        for cellule in rangee:
            if isinstance(cellule.value, str):
                cellule.data_type = "s"  # jamais interprete comme une formule
    f["A1"].font = Font(bold=True, size=14)
    for colonne, largeur in zip("ABCDE", (38, 28, 28, 28, 18)):
        f.column_dimensions[colonne].width = largeur
    sortie = BytesIO()
    classeur.save(sortie)
    return sortie.getvalue()
