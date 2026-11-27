import os
import urllib.request

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
os.makedirs(MODELS_DIR, exist_ok=True)

FILES = {
    "haarcascade_frontalface_default.xml": (
        "https://raw.githubusercontent.com/opencv/opencv/4.x/data/haarcascades/haarcascade_frontalface_default.xml"
    ),
    "face_detection_yunet_2023mar.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
    ),
    "face_recognition_sface_2021dec.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
    ),
}


def download_all():
  for filename, url in FILES.items():
    dest = os.path.join(MODELS_DIR, filename)
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
      print(f"[OK] Đã có sẵn {filename} ({os.path.getsize(dest)} bytes)")
      continue
    print(f"[DOWNLOAD] Đang tải {filename} ...")
    try:
      urllib.request.urlretrieve(url, dest)
      print(f"[SUCCESS] Đã tải {filename} ({os.path.getsize(dest)} bytes)")
    except Exception as e:
      print(f"[WARNING] Không tải được {filename}: {e}")


if __name__ == "__main__":
  download_all()

