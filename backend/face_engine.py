import os
os.environ["NO_ALBUMENTATIONS_UPDATE"] = "1" 
os.environ["OMP_NUM_THREADS"] = "2" 
os.environ["OMP_WAIT_POLICY"] = "PASSIVE" 
os.environ["MKL_NUM_THREADS"] = "2"

import cv2
import numpy as np
from insightface.app import FaceAnalysis

# ─── Settings ────────────────────────────────────────────────────
DET_SIZE = (160, 160)
MATCH_THRESHOLD = 0.50    
MODEL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".insightface"))

class FaceEngine:
    def __init__(self):
        print("[AI] Loading Buffalo_SC Recognition Model (CPU)...")
        self.app = FaceAnalysis(
            name='buffalo_sc',
            root=MODEL_ROOT,
            providers=['CPUExecutionProvider']
        )
        self.app.prepare(ctx_id=0, det_size=DET_SIZE)
        print(f"[AI] Engine ready. Detection size: {DET_SIZE}")

        dummy = np.zeros((160, 160, 3), dtype=np.uint8)
        self.app.get(dummy)
        print("[AI] Warm-up inference complete.")

    def extract_embedding_from_bytes(self, image_bytes: bytes):
        """Extracts the 512-D embedding from raw image bytes."""
        # Convert bytes to numpy array
        nparr = np.frombuffer(image_bytes, np.uint8)
        # Decode image
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            return None, None
            
        faces = self.app.get(img)
        
        if len(faces) == 0:
            return None, None
            
        # Return the embedding of the first (most prominent) face and its bounding box
        return faces[0].normed_embedding, faces[0].bbox.astype(int)

    def compute_centroid(self, embeddings_list):
        """Computes the average (centroid) of a list of embeddings and normalizes it."""
        if not embeddings_list:
            return None
            
        centroid = np.mean(embeddings_list, axis=0)
        final_centroid = centroid / np.linalg.norm(centroid)
        return final_centroid

    def match_face(self, query_embedding, known_vectors, known_ids, known_names):
        """Matches a query embedding against a list of known vectors."""
        if len(known_vectors) == 0:
            return None

        similarities = np.dot(known_vectors, query_embedding)
        print(similarities)
        best_idx = np.argmax(similarities)
        max_sim = similarities[best_idx] 
        # print(f"Max Similarity: {max_sim}")
        
        if max_sim > MATCH_THRESHOLD:
            return {
                "id_number": known_ids[best_idx],
                "name": known_names[best_idx],
                "confidence": float(max_sim)
            }
        return None

# Singleton instance
engine = FaceEngine()
