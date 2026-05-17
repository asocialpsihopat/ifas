"""
Предварительный экспорт модели DiTy/cross-encoder-russian-msmarco в ONNX.

Запускается при сборке Docker-образа (build arg EXPORT_ONNX=true).
Сохраняет ONNX-файлы и токенизатор в /app/models/dity-onnx/.
"""

from pathlib import Path

from optimum.exporters.onnx import main_export
from transformers import AutoTokenizer

MODEL_ID = "DiTy/cross-encoder-russian-msmarco"
OUTPUT = Path("/app/models/dity-onnx")


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)

    print(f"Exporting {MODEL_ID} to ONNX with opset=18...")
    main_export(
        model_name_or_path=MODEL_ID,
        output=str(OUTPUT),
        opset=18,
    )
    print("ONNX export complete, downloading tokenizer...")

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    tokenizer.save_pretrained(str(OUTPUT))
    print("Tokenizer saved.")

    for f in OUTPUT.iterdir():
        if f.suffix in (".bin", ".safetensors"):
            print(f"Removing PyTorch weights: {f.name} ({f.stat().st_size / 1024 / 1024:.1f} MB)")
            f.unlink()

    print(f"Export complete. Files in {OUTPUT}:")
    for f in sorted(OUTPUT.iterdir()):
        size = f.stat().st_size
        print(f"  {f.name} ({size / 1024 / 1024:.1f} MB)" if size > 1024 * 1024 else f"  {f.name} ({size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
