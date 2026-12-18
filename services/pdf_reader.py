
import fitz
import pytesseract

from io import BytesIO
from PIL import Image


def get_ocr_language():
    """Select available English and Telugu OCR languages."""

    available = pytesseract.get_languages(config="")

    selected = [
        language
        for language in ["eng", "tel"]
        if language in available
    ]

    if not selected:
        raise RuntimeError(
            "English OCR language data is missing. "
            "Please install the English language data."
        )

    return "+".join(selected)


def extract_pdf_text(pdf_bytes):
    """
    Extract text from PDFs using normal extraction first.
    Use Tesseract OCR when a page has little selectable text.
    """

    results = []

    try:
        document = fitz.open(
            stream=pdf_bytes,
            filetype="pdf"
        )

        try:
            ocr_language = get_ocr_language()

            for page_number, page in enumerate(document, start=1):

                text = page.get_text("text").strip()
                ocr_used = False

                # Use OCR when normal extraction finds little text
                if len(text) < 30:

                    pix = page.get_pixmap(
                        matrix=fitz.Matrix(2, 2),
                        alpha=False
                    )

                    image = Image.open(
                        BytesIO(pix.tobytes("png"))
                    )

                    text = pytesseract.image_to_string(
                        image,
                        lang=ocr_language
                    ).strip()

                    ocr_used = True

                results.append({
                    "page_number": page_number,
                    "text": text,
                    "ocr_used": ocr_used
                })

        finally:
            document.close()

        return results

    except Exception as error:
        raise ValueError(
            f"Unable to process PDF: {error}"
        ) from error
