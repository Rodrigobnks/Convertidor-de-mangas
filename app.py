import shutil
import subprocess
import tempfile
from pathlib import Path

import streamlit as st
import fitz  # PyMuPDF
from PIL import Image, ImageOps, ImageEnhance, ImageChops
from ebooklib import epub


def limpiar_carpeta(carpeta: Path):
    if carpeta.exists():
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)


def recortar_margenes_blancos(img: Image.Image):
    img = img.convert("RGB")
    fondo = Image.new("RGB", img.size, (255, 255, 255))
    diff = ImageChops.difference(img, fondo)
    diff = ImageOps.grayscale(diff)
    bbox = diff.point(lambda p: 255 if p > 20 else 0).getbbox()

    if bbox:
        return img.crop(bbox)

    return img


def optimizar_imagen_manga(
    img: Image.Image,
    recortar=True,
    mejorar_contraste=True,
    blanco_y_negro=False,
    ancho_objetivo=1072,
):
    img = img.convert("RGB")

    if recortar:
        img = recortar_margenes_blancos(img)

    if mejorar_contraste:
        img = ImageEnhance.Contrast(img).enhance(1.25)
        img = ImageEnhance.Sharpness(img).enhance(1.15)

    if blanco_y_negro:
        img = ImageOps.grayscale(img)
        img = ImageEnhance.Contrast(img).enhance(1.35)
        img = img.convert("RGB")

    if img.width > ancho_objetivo:
        proporcion = ancho_objetivo / img.width
        alto_nuevo = int(img.height * proporcion)
        img = img.resize((ancho_objetivo, alto_nuevo), Image.LANCZOS)

    return img


def pdf_a_imagenes(
    pdf_path,
    output_dir,
    zoom=2.0,
    progreso=None,
    optimizar_kindle=True,
    recortar=True,
    mejorar_contraste=True,
    blanco_y_negro=False,
    ancho_objetivo=1072,
    calidad_jpg=90,
):
    limpiar_carpeta(output_dir)

    doc = fitz.open(pdf_path)
    imagenes = []
    total = len(doc)

    for i, page in enumerate(doc, start=1):
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)

        img_path = output_dir / f"page_{i:04d}.jpg"
        pix.save(str(img_path))

        img = Image.open(img_path).convert("RGB")

        if optimizar_kindle:
            img = optimizar_imagen_manga(
                img,
                recortar=recortar,
                mejorar_contraste=mejorar_contraste,
                blanco_y_negro=blanco_y_negro,
                ancho_objetivo=ancho_objetivo,
            )

        img.save(img_path, "JPEG", quality=calidad_jpg, optimize=True)
        imagenes.append(img_path)

        if progreso:
            progreso.progress(i / total, text=f"Convirtiendo página {i} de {total}")

    doc.close()
    return imagenes


def crear_epub_manga(
    imagenes,
    epub_salida,
    titulo="Manga convertido",
    autor="Desconocido",
    rtl=True,
):
    book = epub.EpubBook()

    book.set_identifier("manga-convertido")
    book.set_title(titulo)
    book.set_language("es")
    book.add_author(autor)

    if rtl:
        book.direction = "rtl"

    css = """
    html, body {
        margin: 0;
        padding: 0;
        background: black;
        width: 100%;
        height: 100%;
    }

    img {
        display: block;
        width: 100%;
        height: auto;
        margin: 0 auto;
    }
    """

    nav_css = epub.EpubItem(
        uid="style_nav",
        file_name="style/nav.css",
        media_type="text/css",
        content=css,
    )
    book.add_item(nav_css)

    spine = ["nav"]
    capitulos = []

    for idx, img_path in enumerate(imagenes, start=1):
        img_name = f"images/{img_path.name}"

        with open(img_path, "rb") as f:
            img_item = epub.EpubItem(
                uid=f"img_{idx}",
                file_name=img_name,
                media_type="image/jpeg",
                content=f.read(),
            )
            book.add_item(img_item)

        chapter = epub.EpubHtml(
            title=f"Página {idx}",
            file_name=f"page_{idx:04d}.xhtml",
            lang="es",
        )

        chapter.content = f"""
        <html>
            <head>
                <link rel="stylesheet" type="text/css" href="style/nav.css"/>
            </head>
            <body>
                <img src="{img_name}" alt="Página {idx}"/>
            </body>
        </html>
        """

        book.add_item(chapter)
        capitulos.append(chapter)
        spine.append(chapter)

    book.toc = tuple(capitulos)
    book.spine = spine

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    epub.write_epub(str(epub_salida), book)


def convertir_a_azw3(epub_path, azw3_path):
    ebook_convert = shutil.which("ebook-convert")

    if not ebook_convert:
        return False, "No encontré Calibre / ebook-convert. En Streamlit Cloud normalmente no estará disponible."

    comando = [
        ebook_convert,
        str(epub_path),
        str(azw3_path),
        "--output-profile",
        "kindle_pw3",
        "--disable-font-rescaling",
    ]

    subprocess.run(comando, check=True)
    return True, "AZW3 generado correctamente."


def main():
    st.set_page_config(
        page_title="PDF Manga a Kindle / EPUB",
        layout="centered",
    )

    st.title("PDF Manga a EPUB / Kindle")

    archivo_pdf = st.file_uploader(
        "Sube tu archivo PDF de manga",
        type=["pdf"],
    )

    col1, col2 = st.columns(2)

    with col1:
        generar_azw3 = st.checkbox(
            "Generar también AZW3 Kindle",
            value=False,
        )

    with col2:
        lectura_rtl = st.checkbox(
            "Lectura manga derecha a izquierda",
            value=True,
        )

    st.subheader("Opciones de conversión")

    calidad_zoom = st.slider(
        "Calidad de lectura del PDF",
        min_value=1.0,
        max_value=3.0,
        value=2.0,
        step=0.5,
    )

    calidad_jpg = st.slider(
        "Calidad JPG de salida",
        min_value=60,
        max_value=100,
        value=90,
        step=5,
    )

    st.subheader("Optimización para Kindle Manga")

    optimizar_kindle = st.checkbox(
        "Optimizar para Kindle Manga",
        value=True,
    )

    col3, col4 = st.columns(2)

    with col3:
        recortar = st.checkbox(
            "Recortar márgenes blancos",
            value=True,
        )

        mejorar_contraste = st.checkbox(
            "Mejorar contraste",
            value=True,
        )

    with col4:
        blanco_y_negro = st.checkbox(
            "Convertir a blanco y negro",
            value=False,
        )

        ancho_objetivo = st.selectbox(
            "Ancho objetivo",
            options=[758, 1072, 1264, 1448],
            index=1,
        )

    st.caption(
        "Recomendado: 1072 para Kindle Paperwhite. "
        "Usa 758 si quieres un archivo más ligero."
    )

    if st.button("Convertir PDF"):
        if archivo_pdf is None:
            st.warning("Primero sube un PDF.")
            return

        nombre_pdf = Path(archivo_pdf.name).stem

        with tempfile.TemporaryDirectory() as temp_dir:
            carpeta_base = Path(temp_dir)
            carpeta_proyecto = carpeta_base / nombre_pdf
            carpeta_imgs = carpeta_proyecto / "imagenes"

            carpeta_proyecto.mkdir(parents=True, exist_ok=True)

            pdf_temporal = carpeta_proyecto / archivo_pdf.name
            epub_salida = carpeta_proyecto / f"{nombre_pdf}.epub"
            azw3_salida = carpeta_proyecto / f"{nombre_pdf}.azw3"

            with open(pdf_temporal, "wb") as f:
                f.write(archivo_pdf.getbuffer())

            progreso = st.progress(0, text="Iniciando conversión...")

            try:
                imagenes = pdf_a_imagenes(
                    pdf_temporal,
                    carpeta_imgs,
                    zoom=calidad_zoom,
                    progreso=progreso,
                    optimizar_kindle=optimizar_kindle,
                    recortar=recortar,
                    mejorar_contraste=mejorar_contraste,
                    blanco_y_negro=blanco_y_negro,
                    ancho_objetivo=ancho_objetivo,
                    calidad_jpg=calidad_jpg,
                )

                progreso.progress(1.0, text="Creando EPUB...")

                crear_epub_manga(
                    imagenes,
                    epub_salida,
                    titulo=nombre_pdf,
                    autor="Convertido desde PDF",
                    rtl=lectura_rtl,
                )

                st.success("EPUB generado correctamente.")

                epub_bytes = epub_salida.read_bytes()

                st.download_button(
                    "Descargar EPUB",
                    data=epub_bytes,
                    file_name=f"{nombre_pdf}.epub",
                    mime="application/epub+zip",
                )

                if generar_azw3:
                    st.write("Generando AZW3...")

                    ok, mensaje = convertir_a_azw3(epub_salida, azw3_salida)

                    if ok:
                        st.success(mensaje)

                        azw3_bytes = azw3_salida.read_bytes()

                        st.download_button(
                            "Descargar AZW3",
                            data=azw3_bytes,
                            file_name=f"{nombre_pdf}.azw3",
                            mime="application/octet-stream",
                        )
                    else:
                        st.warning(mensaje)
                        st.write(
                            "Para AZW3 probablemente te conviene convertir el EPUB "
                            "con Calibre instalado en tu computadora."
                        )

            except Exception as e:
                st.error(f"Ocurrió un error: {e}")


if __name__ == "__main__":
    main()
