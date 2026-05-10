import os

os.environ["HF_HOME"] = "/usr/share/huggingface"

from sentence_transformers import CrossEncoder

print("Exporting DiTy model to ONNX...")
model = CrossEncoder(
    "DiTy/cross-encoder-russian-msmarco",
    backend="onnx",
    model_kwargs={"provider": "CPUExecutionProvider"},
    max_length=512,
)
print("ONNX model exported successfully")
print(f"Model saved to: {model.model_kwargs}")
