"""Optional screenshot OCR. Enabled only when pytesseract and the tesseract binary (with Bengali data) exist."""
import shutil


def is_available() -> bool:
    if not shutil.which("tesseract"):
        return False
    try:
        import pytesseract  # noqa: F401
    except ImportError:
        return False
    return True


def extract_text(fileobj) -> str:
    import pytesseract
    from PIL import Image

    img = Image.open(fileobj)
    img.thumbnail((2000, 2000))
    return pytesseract.image_to_string(img, lang="eng+ben")[:5000]
