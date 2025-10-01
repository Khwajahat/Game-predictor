from typing import Dict, Any, List
import re
import pandas as pd

# Approximate performance maps (illustrative). Values are arbitrary relative scores.
CPU_SCORE_MAP = {
	"i3-8100": 6500,
	"i5-8400": 9000,
	"i5-10400": 11500,
	"i7-8700": 12500,
	"i7-10700": 15000,
	"ryzen 3 1200": 6000,
	"ryzen 5 2600": 11000,
	"ryzen 5 3600": 14000,
	"ryzen 7 3700x": 17000,
}

GPU_SCORE_MAP = {
	"gtx 1050": 4500,
	"gtx 1060": 8000,
	"gtx 1660": 11000,
	"rtx 2060": 13000,
	"rtx 3060": 17000,
	"rtx 3070": 21000,
	"rx 580": 6000,
	"rx 5600 xt": 12000,
	"rx 6600": 15000,
}


def _approx_numeric_from_text(text: str) -> int:
	"""Extract a rough numeric score from a string, fallback if no map entry.
	This is a naive heuristic to allow freeform inputs.
	"""
	digits = re.findall(r"\d+", text)
	if not digits:
		return 0
	# Combine digits to create a rough scale (e.g., 3600 -> 3600)
	try:
		return int(digits[-1])
	except Exception:
		return 0


def _normalize_model_key(text: str) -> str:
	return re.sub(r"\s+", " ", text.strip().lower())


def parse_hardware_inputs(cpu: str, gpu: str, ram: str) -> Dict[str, int]:
	cpu_key = _normalize_model_key(cpu)
	gpu_key = _normalize_model_key(gpu)

	cpu_score = CPU_SCORE_MAP.get(cpu_key)
	gpu_score = GPU_SCORE_MAP.get(gpu_key)

	if cpu_score is None:
		cpu_score = _approx_numeric_from_text(cpu_key)
	if gpu_score is None:
		gpu_score = _approx_numeric_from_text(gpu_key)

	try:
		ram_gb = int(float(re.findall(r"\d+(?:\.\d+)?", ram)[0]))
	except Exception:
		ram_gb = 0

	return {
		"cpu_score": int(cpu_score or 0),
		"gpu_score": int(gpu_score or 0),
		"ram_gb": int(ram_gb or 0),
	}


def _meets_minimums(user: Dict[str, int], row: pd.Series) -> bool:
	return (
		user["cpu_score"] >= int(row.get("min_cpu", 0)) and
		user["gpu_score"] >= int(row.get("min_gpu", 0)) and
		user["ram_gb"] >= int(row.get("min_ram", 0))
	)


def _safety_div(a: float, b: float) -> float:
	if b == 0:
		return 0.0
	return a / b


def _score_against_recommended(user: Dict[str, int], row: pd.Series) -> float:
	"""Higher is better; 1.0 means you meet/exceed recommended specs.
	Below 1.0 indicates how close you are. We clamp to [0, 1.2] for modest boosting.
	"""
	cpu_ratio = _safety_div(user["cpu_score"], float(row.get("rec_cpu", 1)))
	gpu_ratio = _safety_div(user["gpu_score"], float(row.get("rec_gpu", 1)))
	ram_ratio = _safety_div(user["ram_gb"], float(row.get("rec_ram", 1)))

	# Weight GPU slightly more for gaming
	weighted = (0.35 * cpu_ratio) + (0.5 * gpu_ratio) + (0.15 * ram_ratio)
	return max(0.0, min(1.2, weighted))


def score_games(user_specs: Dict[str, int], df: pd.DataFrame, top_k: int = 10) -> List[Dict[str, Any]]:
	required_cols = ["title", "min_cpu", "min_gpu", "min_ram", "rec_cpu", "rec_gpu", "rec_ram"]
	missing = [c for c in required_cols if c not in df.columns]
	if missing:
		raise ValueError(f"Dataset missing columns: {missing}")

	candidates = []
	for _, row in df.iterrows():
		if not _meets_minimums(user_specs, row):
			continue
		score = _score_against_recommended(user_specs, row)
		candidates.append({
			"title": row.get("title", "Unknown"),
			"genre": row.get("genre", ""),
			"score": round(float(score), 3),
			"recommended_specs": {
				"cpu": int(row.get("rec_cpu", 0)),
				"gpu": int(row.get("rec_gpu", 0)),
				"ram": int(row.get("rec_ram", 0)),
			},
			"minimum_specs": {
				"cpu": int(row.get("min_cpu", 0)),
				"gpu": int(row.get("min_gpu", 0)),
				"ram": int(row.get("min_ram", 0)),
			}
		})

	candidates.sort(key=lambda x: x["score"], reverse=True)
	return candidates[:top_k]
