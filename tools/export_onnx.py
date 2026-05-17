"""
Предварительный экспорт модели DiTy/cross-encoder-russian-msmarco в ONNX.

Запускается при сборке Docker-образа (build arg EXPORT_ONNX=true).
Сохраняет ONNX-файлы и токенизатор в /app/models/dity-onnx/.
"""

import os
from pathlib import Path

from optimum.exporters.onnx import main_export
from transformers import AutoTokenizer

MODEL_ID = "DiTy/cross-encoder-russian-msmarco"
OUTPUT = Path("/app/models/dity-onnx")


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)

    print(f"Exporting {MODEL_ID} to ONNX with opset=18...")
    try:
        main_export(
            model_name_or_path=MODEL_ID,
            output=str(OUTPUT),
            task="text-classification",
            opset=18,
        )
    except Exception as exc:
        # optimum 1.23.3 has a bug: tries to delete model.onnx.data in cleanup
        # even when no external data file was created. Ignore if model.onnx exists.
        onnx_file = OUTPUT / "model.onnx"
        if onnx_file.exists() and onnx_file.stat().st_size > 0:
            print(f"Export succeeded (model.onnx: {onnx_file.stat().st_size / 1024 / 1024:.1f} MB)")
            print(f"Ignoring cleanup error (known optimum bug): {exc}")
        else:
            raise

    print("Downloading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    tokenizer.save_pretrained(str(OUTPUT))
    print("Tokenizer saved.")

    for f in list(OUTPUT.iterdir()):
        if f.suffix in (".bin", ".safetensors"):
            size = f.stat().st_size / 1024 / 1024
            print(f"Removing PyTorch weights: {f.name} ({size:.1f} MB)")
            os.remove(f)

    print(f"Export complete. Files in {OUTPUT}:")
    for f in sorted(OUTPUT.iterdir()):
        size = f.stat().st_size
        if size > 1024 * 1024:
            print(f"  {f.name} ({size / 1024 / 1024:.1f} MB)")
        elif size > 1024:
            print(f"  {f.name} ({size / 1024:.1f} KB)")
        else:
            print(f"  {f.name} ({size} B)")


if __name__ == "__main__":
    main()
