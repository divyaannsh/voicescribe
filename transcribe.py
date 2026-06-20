"""
transcribe.py — Step 1: Audio → Raw Transcript via Groq Whisper
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

_client = None


def _get_client() -> Groq:
    """Lazy-init the Groq client so import doesn't fail if key is missing."""
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GROQ_API_KEY not found. "
                "Create a .env file with GROQ_API_KEY=your_key_here"
            )
        _client = Groq(api_key=api_key)
    return _client


def transcribe(audio_path: str) -> str:
    """
    Send an audio file to Groq Whisper and return the raw transcript string.

    Args:
        audio_path: Absolute or relative path to the audio file.
                    Supported formats: mp3, mp4, mpeg, mpga, m4a, wav, webm.

    Returns:
        The transcribed text as a plain string.

    Raises:
        FileNotFoundError: If the audio file does not exist.
        EnvironmentError: If GROQ_API_KEY is not set.
        groq.APIError: On upstream API failures.
    """
    path = Path(audio_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    client = _get_client()

    with open(path, "rb") as audio_file:
        response = client.audio.transcriptions.create(
            model="whisper-large-v3",
            file=audio_file,
            response_format="text",       # plain string, no timestamps needed
            language="en",                # set explicitly for speed + accuracy
        )

    # groq SDK returns a str when response_format="text"
    return response.strip()


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python transcribe.py <path_to_audio_file>")
        sys.exit(1)

    transcript = transcribe(sys.argv[1])
    print("=== TRANSCRIPT ===")
    print(transcript)
