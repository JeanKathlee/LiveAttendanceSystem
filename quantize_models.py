"""
INT8 Quantization Script for InsightFace Models
================================================
Run this ONCE to convert buffalo_sc models from FP32 → INT8.
This gives ~2-3x faster inference on CPU (especially ARM / Raspberry Pi).

Usage:
    python quantize_models.py

The quantized models will be saved alongside the originals with '_int8' suffix.
After quantizing, you'll need to modify face_engine.py to load the INT8 models
(see instructions printed after quantization).
"""

import os
import glob

def quantize():
    try:
        from onnxruntime.quantization import quantize_dynamic, QuantType
    except ImportError:
        print("[ERROR] onnxruntime quantization tools not found.")
        print("Install with: pip install onnxruntime")
        return

    # Find the InsightFace model directory
    model_dir = os.path.expanduser("~/.insightface/models/buffalo_sc")
    
    if not os.path.exists(model_dir):
        print(f"[ERROR] Model directory not found: {model_dir}")
        print("Make sure you've run the app at least once so InsightFace downloads buffalo_sc.")
        print("Or run: python -c \"from insightface.app import FaceAnalysis; FaceAnalysis(name='buffalo_sc')\"")
        return

    onnx_files = glob.glob(os.path.join(model_dir, "*.onnx"))
    
    if not onnx_files:
        print(f"[ERROR] No .onnx files found in {model_dir}")
        return

    # Skip files that are already quantized
    onnx_files = [f for f in onnx_files if '_int8' not in f]
    
    print(f"Found {len(onnx_files)} model(s) to quantize in {model_dir}:\n")
    
    for onnx_file in onnx_files:
        filename = os.path.basename(onnx_file)
        output_file = onnx_file.replace(".onnx", "_int8.onnx")
        
        if os.path.exists(output_file):
            print(f"  [SKIP] {filename} — INT8 version already exists")
            continue
            
        original_size = os.path.getsize(onnx_file) / (1024 * 1024)
        print(f"  [QUANTIZING] {filename} ({original_size:.1f} MB)...")
        
        try:
            quantize_dynamic(
                model_input=onnx_file,
                model_output=output_file,
                weight_type=QuantType.QUInt8
            )
            new_size = os.path.getsize(output_file) / (1024 * 1024)
            ratio = original_size / new_size if new_size > 0 else 0
            print(f"           → {os.path.basename(output_file)} ({new_size:.1f} MB) — {ratio:.1f}x smaller")
        except Exception as e:
            print(f"  [ERROR] Failed to quantize {filename}: {e}")
    
    print("\n" + "=" * 60)
    print("QUANTIZATION COMPLETE")
    print("=" * 60)
    print()
    print("To use the INT8 models, you have two options:")
    print()
    print("Option A (Simple): Replace the original files")
    print(f"  cd {model_dir}")
    print("  # Back up originals first:")
    print("  for f in *.onnx; do [[ ! \"$f\" =~ _int8 ]] && cp \"$f\" \"$f.bak\"; done")
    print("  # Replace with INT8 versions:")
    print("  for f in *_int8.onnx; do cp \"$f\" \"${f/_int8/}\"; done")
    print()
    print("Option B (Manual): Rename the INT8 files to match the original names.")
    print("  InsightFace loads models by their original filenames.")
    print()

if __name__ == "__main__":
    quantize()
