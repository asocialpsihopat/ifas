"""
Предварительный экспорт модели DiTy/cross-encoder-russian-msmarco в ONNX.

Запускается при сборке Docker-образа (build arg EXPORT_ONNX=true).
Сохраняет ONNX-файлы и токенизатор в /app/models/dity-onnx/.
После экспорта выполняет INT8 dynamic quantization для ускорения инференса на CPU.
"""

from pathlib import Path

from onnxruntime.quantization import QuantType, quantize_dynamic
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

    onnx_file = OUTPUT / "model.onnx"
    fp32_size = onnx_file.stat().st_size

    print("Quantizing to INT8 (dynamic, weights only)...")
    temp_file = OUTPUT / "model_int8_tmp.onnx"
    try:
        quantize_dynamic(str(onnx_file), str(temp_file), weight_type=QuantType.QInt8)
        q_size = temp_file.stat().st_size
        temp_file.replace(onnx_file)  # atomic replace FP32 → INT8
        print(
            f"INT8 quantization: {fp32_size / 1024 / 1024:.1f} MB → {q_size / 1024 / 1024:.1f} MB"
        )
    except Exception as exc:
        temp_file.unlink(missing_ok=True)
        print(f"INT8 quantization failed: {exc}")
        print("Keeping FP32 model")

    for f in list(OUTPUT.iterdir()):
        if f.suffix in (".bin", ".safetensors"):
            size = f.stat().st_size / 1024 / 1024
            print(f"Removing PyTorch weights: {f.name} ({size:.1f} MB)")
            f.unlink()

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
