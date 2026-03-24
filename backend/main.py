from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os, io, uuid, math, re, tempfile
from collections import Counter

import numpy as np
import cv2
from PIL import Image as PILImage, ImageChops, ExifTags

app = FastAPI(title="Deepfake Detection API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated ELA images
STATIC_DIR = os.path.join(tempfile.gettempdir(), "deepfake_static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ─── Haar cascade for face detection ───
FACE_CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

# ═══════════════════════════════════════════════════════════════
# UTILITIES
# ═══════════════════════════════════════════════════════════════

def _pil_from_bytes(data: bytes) -> PILImage.Image:
    return PILImage.open(io.BytesIO(data)).convert("RGB")


def _cv2_from_bytes(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def _error_level_analysis(img: PILImage.Image, quality: int = 90) -> dict:
    """
    Error Level Analysis: re-save image at a known quality and compare.
    Manipulated regions will have different error levels compared to the rest.
    """
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    resaved = PILImage.open(buf).convert("RGB")

    diff = ImageChops.difference(img, resaved)
    extrema = diff.getextrema()
    # Scale up for visibility
    scale = 20
    ela_img = diff.point(lambda x: min(x * scale, 255))

    # Save ELA image for frontend
    ela_filename = f"ela_{uuid.uuid4().hex[:8]}.png"
    ela_path = os.path.join(STATIC_DIR, ela_filename)
    ela_img.save(ela_path)

    # Compute statistics on the diff
    diff_arr = np.array(diff, dtype=np.float64)
    mean_err = float(np.mean(diff_arr))
    max_err = float(np.max(diff_arr))
    std_err = float(np.std(diff_arr))

    # High std relative to mean indicates uneven compression → possible tampering
    ela_score = min(100.0, (std_err / (mean_err + 1e-6)) * 15 + (max_err / 255) * 30)

    return {
        "ela_image_url": f"/static/{ela_filename}",
        "mean_error": round(mean_err, 2),
        "max_error": round(max_err, 2),
        "std_error": round(std_err, 2),
        "ela_score": round(ela_score, 1),
        "detail": (
            f"Mean pixel error: {mean_err:.2f}, Max: {max_err:.2f}, Std: {std_err:.2f}. "
            + ("High variance suggests possible localized manipulation."
               if std_err > 5 else "Error distribution is uniform — consistent compression.")
        )
    }


def _face_detection_analysis(cv_img: np.ndarray) -> dict:
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    faces = FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
    num_faces = len(faces)

    checks = []
    face_score = 0

    if num_faces == 0:
        checks.append({"check": "Face Detection", "status": "info", "detail": "No faces detected in the image."})
    else:
        checks.append({"check": "Face Detection", "status": "pass", "detail": f"Detected {num_faces} face(s)."})

        for i, (x, y, w, h) in enumerate(faces):
            face_roi = gray[y:y+h, x:x+w]
            # Edge density in face region (deepfakes often have blurry edges)
            laplacian_var = cv2.Laplacian(face_roi, cv2.CV_64F).var()
            if laplacian_var < 100:
                checks.append({
                    "check": f"Face #{i+1} Sharpness",
                    "status": "fail",
                    "detail": f"Low sharpness (Laplacian variance: {laplacian_var:.1f}). Possible GAN-generated face blur."
                })
                face_score += 25
            else:
                checks.append({
                    "check": f"Face #{i+1} Sharpness",
                    "status": "pass",
                    "detail": f"Sharpness is normal (Laplacian variance: {laplacian_var:.1f})."
                })

            # Check face symmetry
            left_half = face_roi[:, :w//2]
            right_half = cv2.flip(face_roi[:, w//2:], 1)
            min_w = min(left_half.shape[1], right_half.shape[1])
            if min_w > 0:
                sym_diff = np.mean(np.abs(left_half[:, :min_w].astype(float) - right_half[:, :min_w].astype(float)))
                if sym_diff < 10:
                    checks.append({
                        "check": f"Face #{i+1} Symmetry",
                        "status": "fail",
                        "detail": f"Unusually high facial symmetry (diff: {sym_diff:.1f}). GAN faces tend to be abnormally symmetric."
                    })
                    face_score += 20
                else:
                    checks.append({
                        "check": f"Face #{i+1} Symmetry",
                        "status": "pass",
                        "detail": f"Natural facial asymmetry detected (diff: {sym_diff:.1f})."
                    })

    return {
        "num_faces": num_faces,
        "checks": checks,
        "face_score": min(face_score, 60)
    }


def _metadata_analysis(img: PILImage.Image) -> dict:
    exif_data = {}
    try:
        raw_exif = img._getexif()
        if raw_exif:
            for tag_id, value in raw_exif.items():
                tag = ExifTags.TAGS.get(tag_id, tag_id)
                if isinstance(value, bytes):
                    continue  # skip binary blobs
                exif_data[str(tag)] = str(value)[:200]
    except Exception:
        pass

    checks = []
    meta_score = 0

    if not exif_data:
        checks.append({
            "check": "EXIF Metadata",
            "status": "fail",
            "detail": "No EXIF metadata found. AI-generated images typically lack camera metadata."
        })
        meta_score += 20
    else:
        checks.append({
            "check": "EXIF Metadata",
            "status": "pass",
            "detail": f"Found {len(exif_data)} EXIF tags (e.g. {', '.join(list(exif_data.keys())[:5])})."
        })
        if "Software" in exif_data:
            sw = exif_data["Software"].lower()
            if any(kw in sw for kw in ["photoshop", "gimp", "affinity", "lightroom"]):
                checks.append({
                    "check": "Editing Software",
                    "status": "warning",
                    "detail": f"Editing software detected: {exif_data['Software']}. Image may have been post-processed."
                })
                meta_score += 10

    return {
        "exif": exif_data,
        "checks": checks,
        "meta_score": meta_score
    }


def _pixel_statistics(cv_img: np.ndarray) -> dict:
    checks = []
    px_score = 0

    hsv = cv2.cvtColor(cv_img, cv2.COLOR_BGR2HSV)
    saturation = hsv[:, :, 1]
    mean_sat = float(np.mean(saturation))
    std_sat = float(np.std(saturation))

    if std_sat < 20:
        checks.append({
            "check": "Color Saturation Uniformity",
            "status": "fail",
            "detail": f"Very uniform saturation (std: {std_sat:.1f}). Natural photos usually have wider saturation variance."
        })
        px_score += 15
    else:
        checks.append({
            "check": "Color Saturation Uniformity",
            "status": "pass",
            "detail": f"Saturation variance is natural (std: {std_sat:.1f})."
        })

    # Noise analysis – estimate noise level
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    noise_sigma = float(np.std(cv2.Laplacian(gray, cv2.CV_64F)))
    if noise_sigma < 5:
        checks.append({
            "check": "Noise Level",
            "status": "fail",
            "detail": f"Extremely low noise ({noise_sigma:.1f}). AI-generated images are often unnaturally clean."
        })
        px_score += 15
    else:
        checks.append({
            "check": "Noise Level",
            "status": "pass",
            "detail": f"Noise level is consistent with a real camera ({noise_sigma:.1f})."
        })

    return {
        "checks": checks,
        "pixel_score": min(px_score, 30)
    }


# ═══════════════════════════════════════════════════════════════
# IMAGE ENDPOINT
# ═══════════════════════════════════════════════════════════════

@app.post("/api/analyze/image")
async def analyze_image(file: UploadFile = File(...)):
    data = await file.read()

    pil_img = _pil_from_bytes(data)
    cv_img = _cv2_from_bytes(data)

    ela = _error_level_analysis(pil_img)
    face = _face_detection_analysis(cv_img)
    meta = _metadata_analysis(pil_img)
    pixel = _pixel_statistics(cv_img)

    # Weighted composite score
    composite = (
        ela["ela_score"] * 0.35 +
        face["face_score"] * 0.30 +
        meta["meta_score"] * 0.15 +
        pixel["pixel_score"] * 0.20
    )
    composite = min(round(composite, 1), 99.9)

    all_checks = (
        [{"check": "Error Level Analysis", "status": "fail" if ela["ela_score"] > 30 else "pass", "detail": ela["detail"]}]
        + face["checks"]
        + meta["checks"]
        + pixel["checks"]
    )

    if composite > 60:
        verdict = "Likely Deepfake"
    elif composite > 35:
        verdict = "Suspicious"
    else:
        verdict = "Likely Authentic"

    return {
        "status": "success",
        "type": "image",
        "filename": file.filename,
        "results": {
            "score": composite,
            "verdict": verdict,
            "checks": all_checks,
            "ela_image_url": ela["ela_image_url"],
            "metadata": meta["exif"],
            "explanations": [c["detail"] for c in all_checks]
        }
    }


# ═══════════════════════════════════════════════════════════════
# VIDEO ENDPOINT
# ═══════════════════════════════════════════════════════════════

@app.post("/api/analyze/video")
async def analyze_video(file: UploadFile = File(...)):
    data = await file.read()

    # Write to temp file for OpenCV
    tmp_path = os.path.join(STATIC_DIR, f"vid_{uuid.uuid4().hex[:8]}{os.path.splitext(file.filename or '.mp4')[1]}")
    with open(tmp_path, "wb") as f:
        f.write(data)

    cap = cv2.VideoCapture(tmp_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    duration = total_frames / fps if fps > 0 else 0

    checks = []
    checks.append({
        "check": "Video Info",
        "status": "info",
        "detail": f"Duration: {duration:.1f}s, FPS: {fps:.1f}, Total frames: {total_frames}"
    })

    # Sample up to 10 evenly spaced frames
    sample_count = min(10, total_frames)
    sample_indices = [int(i * total_frames / sample_count) for i in range(sample_count)] if sample_count > 0 else []

    frame_scores = []
    face_counts = []
    sharpness_vals = []
    histograms = []

    for idx in sample_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Sharpness
        lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        sharpness_vals.append(lap_var)

        # Face detection
        faces = FACE_CASCADE.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
        face_counts.append(len(faces))

        # Color histogram
        hist = cv2.calcHist([frame], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
        hist = cv2.normalize(hist, hist).flatten()
        histograms.append(hist)

    cap.release()

    video_score = 0

    # ── Temporal consistency (histogram correlation between consecutive frames)
    if len(histograms) >= 2:
        correlations = []
        for i in range(len(histograms) - 1):
            corr = cv2.compareHist(histograms[i], histograms[i+1], cv2.HISTCMP_CORREL)
            correlations.append(corr)
        avg_corr = float(np.mean(correlations))
        min_corr = float(np.min(correlations))

        if min_corr < 0.5:
            checks.append({
                "check": "Temporal Consistency",
                "status": "fail",
                "detail": f"Sharp visual discontinuity between frames (min correlation: {min_corr:.3f}). Possible splicing."
            })
            video_score += 25
        elif avg_corr < 0.8:
            checks.append({
                "check": "Temporal Consistency",
                "status": "warning",
                "detail": f"Moderate frame-to-frame variation (avg correlation: {avg_corr:.3f})."
            })
            video_score += 10
        else:
            checks.append({
                "check": "Temporal Consistency",
                "status": "pass",
                "detail": f"Frames are temporally consistent (avg correlation: {avg_corr:.3f})."
            })

    # ── Face count consistency
    if face_counts:
        unique_counts = set(face_counts)
        if len(unique_counts) > 2:
            checks.append({
                "check": "Face Tracking Consistency",
                "status": "fail",
                "detail": f"Face count fluctuates widely across frames ({sorted(unique_counts)}). Deepfake face injection may cause flickering detection."
            })
            video_score += 20
        else:
            checks.append({
                "check": "Face Tracking Consistency",
                "status": "pass",
                "detail": f"Face count is stable across sampled frames (counts: {sorted(unique_counts)})."
            })

    # ── Sharpness consistency
    if sharpness_vals:
        sharp_std = float(np.std(sharpness_vals))
        sharp_mean = float(np.mean(sharpness_vals))
        if sharp_mean < 80:
            checks.append({
                "check": "Frame Sharpness",
                "status": "fail",
                "detail": f"Overall low sharpness (mean Laplacian var: {sharp_mean:.1f}). This can indicate GAN-generated frames."
            })
            video_score += 15
        elif sharp_std > sharp_mean * 0.5:
            checks.append({
                "check": "Frame Sharpness",
                "status": "warning",
                "detail": f"Sharpness varies significantly (mean: {sharp_mean:.1f}, std: {sharp_std:.1f})."
            })
            video_score += 8
        else:
            checks.append({
                "check": "Frame Sharpness",
                "status": "pass",
                "detail": f"Frame sharpness is consistent (mean: {sharp_mean:.1f}, std: {sharp_std:.1f})."
            })

    # ── Run ELA on first frame
    ela_detail = "N/A"
    ela_url = None
    if sample_indices:
        cap2 = cv2.VideoCapture(tmp_path)
        cap2.set(cv2.CAP_PROP_POS_FRAMES, sample_indices[0])
        ret, first_frame = cap2.read()
        cap2.release()
        if ret:
            pil_frame = PILImage.fromarray(cv2.cvtColor(first_frame, cv2.COLOR_BGR2RGB))
            ela = _error_level_analysis(pil_frame)
            ela_detail = ela["detail"]
            ela_url = ela["ela_image_url"]
            if ela["ela_score"] > 30:
                checks.append({
                    "check": "Frame ELA",
                    "status": "fail",
                    "detail": f"First frame ELA: {ela_detail}"
                })
                video_score += 15
            else:
                checks.append({
                    "check": "Frame ELA",
                    "status": "pass",
                    "detail": f"First frame ELA: {ela_detail}"
                })

    # Cleanup temp video
    try:
        os.remove(tmp_path)
    except Exception:
        pass

    video_score = min(round(video_score, 1), 99.9)

    if video_score > 50:
        verdict = "Likely Deepfake"
    elif video_score > 25:
        verdict = "Suspicious"
    else:
        verdict = "Likely Authentic"

    return {
        "status": "success",
        "type": "video",
        "filename": file.filename,
        "results": {
            "score": video_score,
            "verdict": verdict,
            "checks": checks,
            "ela_image_url": ela_url,
            "explanations": [c["detail"] for c in checks]
        }
    }


# ═══════════════════════════════════════════════════════════════
# TEXT ENDPOINT
# ═══════════════════════════════════════════════════════════════

def _text_analysis(text: str) -> dict:
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    words = re.findall(r'\b\w+\b', text.lower())
    word_count = len(words)
    sentence_count = max(len(sentences), 1)

    checks = []
    text_score = 0

    # ── 1. Burstiness (sentence length variance)
    lengths = [len(s.split()) for s in sentences if s.strip()]
    if lengths:
        mean_len = float(np.mean(lengths))
        std_len = float(np.std(lengths))
        burstiness = std_len / (mean_len + 1e-6)

        if burstiness < 0.3:
            checks.append({
                "check": "Sentence Burstiness",
                "status": "fail",
                "detail": f"Very uniform sentence lengths (burstiness: {burstiness:.2f}). AI text tends to have low variance in sentence length."
            })
            text_score += 25
        elif burstiness < 0.5:
            checks.append({
                "check": "Sentence Burstiness",
                "status": "warning",
                "detail": f"Moderate sentence length variation (burstiness: {burstiness:.2f})."
            })
            text_score += 10
        else:
            checks.append({
                "check": "Sentence Burstiness",
                "status": "pass",
                "detail": f"High sentence length variation (burstiness: {burstiness:.2f}), typical of human writing."
            })

    # ── 2. Vocabulary richness (Type-Token Ratio)
    if word_count > 0:
        unique_words = len(set(words))
        ttr = unique_words / word_count

        if word_count > 50 and ttr > 0.85:
            checks.append({
                "check": "Vocabulary Richness",
                "status": "warning",
                "detail": f"Unusually rich vocabulary (TTR: {ttr:.2f}). LLMs sometimes use overly diverse vocabulary."
            })
            text_score += 10
        elif word_count > 50 and ttr < 0.35:
            checks.append({
                "check": "Vocabulary Richness",
                "status": "warning",
                "detail": f"Low vocabulary diversity (TTR: {ttr:.2f}). May indicate repetitive generation."
            })
            text_score += 10
        else:
            checks.append({
                "check": "Vocabulary Richness",
                "status": "pass",
                "detail": f"Vocabulary diversity is in normal range (TTR: {ttr:.2f}, {unique_words} unique / {word_count} total)."
            })

    # ── 3. Repetition patterns (repeated n-grams)
    if word_count >= 10:
        trigrams = [tuple(words[i:i+3]) for i in range(len(words)-2)]
        trigram_counts = Counter(trigrams)
        repeated = {k: v for k, v in trigram_counts.items() if v >= 3}

        if repeated:
            top = sorted(repeated.items(), key=lambda x: -x[1])[:3]
            examples = ", ".join([f"'{' '.join(k)}' (×{v})" for k, v in top])
            checks.append({
                "check": "Repetition Patterns",
                "status": "fail",
                "detail": f"Found repeated 3-grams: {examples}. LLMs sometimes loop on phrases."
            })
            text_score += 15
        else:
            checks.append({
                "check": "Repetition Patterns",
                "status": "pass",
                "detail": "No unusual repetition of phrases detected."
            })

    # ── 4. Average word length (AI text often uses slightly longer words)
    if word_count > 0:
        avg_word_len = float(np.mean([len(w) for w in words]))
        if avg_word_len > 6.0:
            checks.append({
                "check": "Average Word Length",
                "status": "warning",
                "detail": f"High average word length ({avg_word_len:.1f} chars). AI tends to prefer sophisticated vocabulary."
            })
            text_score += 10
        else:
            checks.append({
                "check": "Average Word Length",
                "status": "pass",
                "detail": f"Average word length is typical ({avg_word_len:.1f} chars)."
            })

    # ── 5. Sentence starters diversity
    if sentence_count >= 5:
        starters = [s.strip().split()[0].lower() for s in sentences if s.strip()]
        starter_counts = Counter(starters)
        most_common_starter, mc_count = starter_counts.most_common(1)[0]
        starter_ratio = mc_count / sentence_count

        if starter_ratio > 0.4:
            checks.append({
                "check": "Sentence Starter Diversity",
                "status": "fail",
                "detail": f"'{most_common_starter.capitalize()}' starts {mc_count}/{sentence_count} sentences ({starter_ratio:.0%}). AI text often has repetitive openings."
            })
            text_score += 15
        else:
            checks.append({
                "check": "Sentence Starter Diversity",
                "status": "pass",
                "detail": f"Sentence starters are diverse. Most common: '{most_common_starter}' ({mc_count}/{sentence_count})."
            })

    # ── 6. Punctuation variety
    punct_counts = Counter(c for c in text if c in '.,;:!?—–-()[]"\'')
    has_semicolons = punct_counts.get(';', 0) > 0
    has_dashes = punct_counts.get('—', 0) + punct_counts.get('–', 0) + punct_counts.get('-', 0) > 0
    has_parens = punct_counts.get('(', 0) > 0
    variety_score = sum([has_semicolons, has_dashes, has_parens])

    if sentence_count >= 5 and variety_score == 0:
        checks.append({
            "check": "Punctuation Variety",
            "status": "warning",
            "detail": "Only basic punctuation used (periods, commas). Human writing typically includes dashes, parentheses, etc."
        })
        text_score += 8
    else:
        checks.append({
            "check": "Punctuation Variety",
            "status": "pass",
            "detail": f"Good punctuation variety (semicolons: {has_semicolons}, dashes: {has_dashes}, parentheses: {has_parens})."
        })

    text_score = min(round(text_score, 1), 99.9)

    if text_score > 50:
        verdict = "Likely AI-Generated"
    elif text_score > 25:
        verdict = "Suspicious"
    else:
        verdict = "Likely Human-Written"

    return {
        "score": text_score,
        "verdict": verdict,
        "checks": checks,
        "stats": {
            "word_count": word_count,
            "sentence_count": sentence_count,
            "unique_words": len(set(words)),
        },
        "explanations": [c["detail"] for c in checks]
    }


@app.post("/api/analyze/text")
async def analyze_text(text: str = Form(...)):
    result = _text_analysis(text)
    return {
        "status": "success",
        "type": "text",
        "results": result
    }

# ═══════════════════════════════════════════════════════════════
# FRONTEND STATIC SERVING
# ═══════════════════════════════════════════════════════════════

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_BUILD_DIR = os.path.join(BASE_DIR, "dist")

# Only mount if the directory actually exists (prevents crashes during development if not built yet)
if os.path.isdir(FRONTEND_BUILD_DIR):
    # Mount the /assets directory for JS/CSS files generated by Vite
    assets_dir = os.path.join(FRONTEND_BUILD_DIR, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend_assets")
        
    # Also mount the /frames directory for the 3D scroll animation images
    frames_dir = os.path.join(FRONTEND_BUILD_DIR, "frames")
    if os.path.isdir(frames_dir):
        app.mount("/frames", StaticFiles(directory=frames_dir), name="frontend_frames")

    @app.get("/")
    async def serve_frontend():
        return FileResponse(os.path.join(FRONTEND_BUILD_DIR, "index.html"))

    @app.get("/{catchall:path}")
    async def serve_react_app(catchall: str):
        # Allow API routes to 404 naturally if not found, don't return index.html for them
        if catchall.startswith("api/") or catchall.startswith("static/"):
            return {"detail": "Not Found"}
        return FileResponse(os.path.join(FRONTEND_BUILD_DIR, "index.html"))
