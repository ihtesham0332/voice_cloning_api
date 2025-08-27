import io
import logging
import sys
import torch
import torchaudio
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import StreamingResponse
from chatterbox.tts import ChatterboxTTS

# -------------------------------
# Logging config
# -------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# -------------------------------
# FastAPI app
# -------------------------------
app = FastAPI(
    title="Chatterbox TTS Voice Cloning API",
    description="Clone voices with chatterbox-tts",
    version="1.0.0",
)

# -------------------------------
# Device & Model initialization
# -------------------------------
device = "cuda" if torch.cuda.is_available() else "cpu"
logger.info(f"Using device: {device}")

try:
    model = ChatterboxTTS.from_pretrained(device=device)
    logger.info("ChatterboxTTS model loaded successfully")
except Exception as e:
    logger.error(f"Failed to load model: {e}")
    model = None


# -------------------------------
# Endpoints
# -------------------------------
@app.get("/health")
def health():
    """Health check endpoint"""
    return {"status": "ok", "model_loaded": model is not None, "device": device}


@app.post("/clone-voice")
async def clone_voice(
    text: str = Form(...), reference_audio: UploadFile = File(...)
):
    """
    Clone a voice by providing text and a short reference audio (WAV or MP3).
    Returns: synthesized audio as WAV.
    """
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    try:
        # -------------------------------
        # Validate inputs
        # -------------------------------
        if not text.strip():
            raise HTTPException(status_code=400, detail="Text input cannot be empty")
        if not reference_audio.filename.lower().endswith((".wav", ".mp3")):
            raise HTTPException(status_code=400, detail="Reference audio must be WAV or MP3")

        # -------------------------------
        # Load and preprocess reference audio
        # -------------------------------
        audio_bytes = await reference_audio.read()
        audio_buffer = io.BytesIO(audio_bytes)
        waveform, sample_rate = torchaudio.load(audio_buffer)
        logger.info(f"Reference audio: shape={waveform.shape}, sr={sample_rate}")

        # Resample if needed
        if sample_rate != model.sr:
            logger.info(f"Resampling {sample_rate} → {model.sr}")
            resampler = torchaudio.transforms.Resample(sample_rate, model.sr)
            waveform = resampler(waveform)

        # Convert stereo → mono
        if waveform.shape[0] > 1:
            waveform = waveform.mean(dim=0, keepdim=True)
            logger.info("Converted stereo to mono")

        # Normalize
        if waveform.abs().max() > 0:
            waveform = waveform / waveform.abs().max() * 0.9

        # Save preprocessed audio to buffer
        audio_buffer = io.BytesIO()
        torchaudio.save(audio_buffer, waveform, model.sr, format="wav")
        audio_buffer.seek(0)

        # -------------------------------
        # Generate cloned voice
        # -------------------------------
        logger.info(f"Generating audio for text: {text[:50]}...")
        wav = model.generate(text, audio_prompt_path=audio_buffer)

        # Fix tensor dimensions
        if wav.ndim == 3:
            if wav.shape[0] == 1:
                wav = wav[0]
            elif wav.shape[1] == 1:
                wav = wav[:, 0, :]
            elif wav.shape[2] == 1:
                wav = wav[:, :, 0]
            else:
                raise ValueError(f"Unexpected 3D tensor shape: {wav.shape}")
        elif wav.ndim == 1:
            wav = wav.unsqueeze(0)
        elif wav.ndim != 2:
            raise ValueError(f"Unexpected tensor shape: {wav.shape}")

        # Ensure correct type/device
        wav = wav.to(torch.float32).cpu()

        # -------------------------------
        # Return WAV file
        # -------------------------------
        output_buffer = io.BytesIO()
        torchaudio.save(output_buffer, wav, model.sr, format="wav")
        output_buffer.seek(0)

        logger.info("Audio generated successfully")
        return StreamingResponse(
            output_buffer,
            media_type="audio/wav",
            headers={"Content-Disposition": "attachment; filename=output.wav"},
        )

    except Exception as e:
        logger.error(f"Error in /clone-voice: {e}")
        raise HTTPException(status_code=500, detail=str(e))
