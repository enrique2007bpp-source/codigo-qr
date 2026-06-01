from io import BytesIO

import qrcode
from flask import send_file


def qr_png_response(value: str, download_name: str, as_attachment: bool = False):
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(value)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return send_file(
        buffer,
        mimetype="image/png",
        as_attachment=as_attachment,
        download_name=download_name,
        max_age=0,
    )
