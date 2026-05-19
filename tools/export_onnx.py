"""
Предварительный экспорт модели DiTy/cross-encoder-russian-msmarco в ONNX.

Запускается при сборке Docker-образа (build arg EXPORT_ONNX=true)
или вручную через make export-onnx для пре-экспорта в onnx_cache/.

Сохраняет ONNX-файлы и токенизатор в указанную директорию.
После экспорта выполняет INT8 dynamic quantization для ускорения инференса на CPU.
"""

import argparse
from pathlib import Path

from onnxruntime.quantization import QuantType, quantize_dynamic
from optimum.exporters.onnx import main_export
from transformers import AutoTokenizer

MODEL_ID = "DiTy/cross-encoder-russian-msmarco"
DEFAULT_OUTPUT = Path("/app/models/dity-onnx")


def main(output_dir: Path, check_existing: bool) -> None:
    if check_existing and (output_dir / "model.onnx").exists():
        size = (output_dir / "model.onnx").stat().st_size / 1024 / 1024
        print(f"ONNX model already exists at {output_dir} ({size:.1f} MB), skipping export")
        return

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Exporting {MODEL_ID} to ONNX with opset=18...")
    try:
        main_export(
            model_name_or_path=MODEL_ID,
            output=str(output_dir),
            task="text-classification",
            opset=18,
        )
    except Exception as exc:
        onnx_file = output_dir / "model.onnx"
        if onnx_file.exists() and onnx_file.stat().st_size > 0:
            print(f"Export succeeded (model.onnx: {onnx_file.stat().st_size / 1024 / 1024:.1f} MB)")
            print(f"Ignoring cleanup error (known optimum bug): {exc}")
        else:
            raise

    print("Downloading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    tokenizer.save_pretrained(str(output_dir))
    print("Tokenizer saved.")

    onnx_file = output_dir / "model.onnx"
    fp32_size = onnx_file.stat().st_size

    print("Quantizing to INT8 (dynamic, weights only)...")
    temp_file = output_dir / "model_int8_tmp.onnx"
    try:
        quantize_dynamic(str(onnx_file), str(temp_file), weight_type=QuantType.QInt8)
        q_size = temp_file.stat().st_size
        temp_file.replace(onnx_file)
        print(
            f"INT8 quantization: {fp32_size / 1024 / 1024:.1f} MB → {q_size / 1024 / 1024:.1f} MB"
        )
    except Exception as exc:
        temp_file.unlink(missing_ok=True)
        print(f"INT8 quantization failed: {exc}")
        print("Keeping FP32 model")

    for f in list(output_dir.iterdir()):
        if f.suffix in (".bin", ".safetensors"):
            size = f.stat().st_size / 1024 / 1024
            print(f"Removing PyTorch weights: {f.name} ({size:.1f} MB)")
            f.unlink()

    print(f"Export complete. Files in {output_dir}:")
    for f in sorted(output_dir.iterdir()):
        size = f.stat().st_size
        if size > 1024 * 1024:
            print(f"  {f.name} ({size / 1024 / 1024:.1f} MB)")
        elif size > 1024:
            print(f"  {f.name} ({size / 1024:.1f} KB)")
        else:
            print(f"  {f.name} ({size} B)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export DiTy reranker to ONNX")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output directory (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--check-existing",
        action="store_true",
        help="Skip export if model.onnx already exists in output dir",
    )
    args = parser.parse_args()
    main(args.output_dir, args.check_existing)
