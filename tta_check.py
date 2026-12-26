"""Read-only sensitivity check for the visual ensemble on a single photo."""
import io
from statistics import mean

from PIL import Image, ImageEnhance, ImageOps

from model_support import combined_support


def compare_views(data, result, predict):
    grade = result["nihai_sinif"]
    original = result["support_index"]
    visual, weight = original["parts"]["Görsel modeller"]
    rows = [("Orijinal", result["ham_tahmin"], visual)]
    with Image.open(io.BytesIO(data)) as source:
        rgb = ImageOps.exif_transpose(source).convert("RGB")
    # Keep the full field of view. Do not re-run detection, grading or measurement.
    for name, transform in (
        ("Yatay yansıma", ImageOps.mirror),
        ("Kontrast +%10", lambda im: ImageEnhance.Contrast(im).enhance(1.1)),
        ("Parlaklık +%10", lambda im: ImageEnhance.Brightness(im).enhance(1.1)),
        ("Parlaklık −%10", lambda im: ImageEnhance.Brightness(im).enhance(0.9)),
    ):
        with transform(rgb) as variant, io.BytesIO() as stream:
            variant.save(stream, format="PNG", compress_level=1)
            pred = predict(stream.getvalue(), None)
        share = combined_support({"nihai_sinif": grade}, pred["member_support"])
        rows.append((name, pred["ham_tahmin"], share["value"]))
    # Change only the visual term in the comparison, retaining the original weights.
    delta = weight * (mean(row[2] for row in rows) - visual)
    return {
        "views": rows,
        "matches": sum(label == rows[0][1] for _, label, _ in rows[1:]),
        "value": min(1.0, max(0.0, original["value"] + delta)),
    }
