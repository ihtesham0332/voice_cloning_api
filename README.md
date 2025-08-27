# Chatterbox TTS FastAPI (Docker)

## Build locally

docker build -t chatterbox-tts-api:latest .

## Run locally (mount your model folder)

docker run --rm -p 7860:7860
  -v /path/to/your/models:/models
  -e MODEL_PATH=/models
  chatterbox-tts-api:latest

## Test endpoints

# Health

curl http://localhost:7860/health

# Text synth

curl -X POST "http://localhost:7860/synthesize" -H "Content-Type: application/json"
 -d '{"text":"Hello world!"}' --output hello.wav

# Clone (multipart)

curl -X POST "http://localhost:7860/clone"
 -F "text=This is a clone test"
 -F "reference=@/path/to/ref.wav" --output cloned.wav
