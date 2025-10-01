from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import pandas as pd
import os
from recommender import parse_hardware_inputs, score_games

app = Flask(__name__, static_folder="frontend", static_url_path="/")
CORS(app)

DATA_PATH = os.path.join(os.path.dirname(__file__), 'data', 'games.csv')


@app.route('/')
def index():
	return send_from_directory(app.static_folder, 'index.html')


@app.route('/api/recommend', methods=['POST'])
def recommend():
	try:
		payload = request.get_json(force=True) or {}
		cpu_input = str(payload.get('cpu', '')).strip()
		gpu_input = str(payload.get('gpu', '')).strip()
		ram_input = str(payload.get('ram', '')).strip()

		user_specs = parse_hardware_inputs(cpu_input, gpu_input, ram_input)

		if not os.path.exists(DATA_PATH):
			return jsonify({"error": "Dataset not found at data/games.csv"}), 500

		df = pd.read_csv(DATA_PATH)
		results = score_games(user_specs, df, top_k=10)
		return jsonify({
			"user_specs": user_specs,
			"results": results
		})
	except Exception as e:
		return jsonify({"error": str(e)}), 400


@app.route('/<path:path>')
def static_proxy(path):
	# Serve other frontend assets
	return send_from_directory(app.static_folder, path)


if __name__ == '__main__':
	port = int(os.environ.get('PORT', 5000))
	app.run(host='127.0.0.1', port=port, debug=True)
