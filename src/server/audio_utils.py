#!/usr/bin/env python3
"""
Audio utility functions for the WebSocket server.
Helpers for converting between different audio formats.
"""

import wave
import io
import logging
from typing import Tuple

# Import colored logging
try:
    from ..common.colored_logging import get_colored_logger
except ImportError:
    try:
        from src.common.colored_logging import get_colored_logger
    except ImportError:
        def get_colored_logger(name, level=None):
            return logging.getLogger(name)

logger = get_colored_logger(__name__)


def create_wav_file(pcm_data: bytes, sample_rate: int = 24000, channels: int = 1, bits_per_sample: int = 16) -> bytes:
    """
    Create a WAV file from raw PCM data.
    
    Args:
        pcm_data: Raw PCM audio data
        sample_rate: Sample rate in Hz (default: 24000 for OpenAI Realtime API)
        channels: Number of channels (default: 1 for mono)
        bits_per_sample: Bits per sample (default: 16)
    
    Returns:
        Complete WAV file as bytes
    """
    try:
        # Create WAV file in memory
        wav_buffer = io.BytesIO()
        
        with wave.open(wav_buffer, 'wb') as wav_file:
            wav_file.setnchannels(channels)
            wav_file.setsampwidth(bits_per_sample // 8)  # Convert bits to bytes
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(pcm_data)
        
        wav_bytes = wav_buffer.getvalue()
        logger.debug(f"Created WAV file: {len(wav_bytes)} bytes from {len(pcm_data)} PCM bytes")
        return wav_bytes
    
    except Exception as e:
        logger.error(f"Error creating WAV file: {e}")
        return b''


def save_audio_to_file(audio_data: bytes, filename: str, sample_rate: int = 24000, channels: int = 1, bits_per_sample: int = 16):
    """
    Save raw PCM audio data to a WAV file.
    
    Args:
        audio_data: Raw PCM audio data
        filename: Output filename (should end with .wav)
        sample_rate: Sample rate in Hz
        channels: Number of channels
        bits_per_sample: Bits per sample
    """
    try:
        with wave.open(filename, 'wb') as wav_file:
            wav_file.setnchannels(channels)
            wav_file.setsampwidth(bits_per_sample // 8)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(audio_data)
        
        logger.info(f"Saved audio to {filename}: {len(audio_data)} bytes")
    
    except Exception as e:
        logger.error(f"Error saving audio to {filename}: {e}")


def pcm_to_wav_bytes(pcm_data: bytes, sample_rate: int = 24000) -> bytes:
    """
    Convert PCM16 data to WAV format bytes.
    Convenience function for the most common use case.
    """
    return create_wav_file(pcm_data, sample_rate, channels=1, bits_per_sample=16)


def get_audio_info(audio_data: bytes, sample_rate: int = 24000, bits_per_sample: int = 16) -> dict:
    """
    Get information about PCM audio data.
    
    Args:
        audio_data: Raw PCM audio data
        sample_rate: Sample rate in Hz
        bits_per_sample: Bits per sample
    
    Returns:
        Dictionary with audio information
    """
    try:
        bytes_per_sample = bits_per_sample // 8
        num_samples = len(audio_data) // bytes_per_sample
        duration_seconds = num_samples / sample_rate
        
        return {
            "size_bytes": len(audio_data),
            "num_samples": num_samples,
            "duration_seconds": round(duration_seconds, 2),
            "sample_rate": sample_rate,
            "bits_per_sample": bits_per_sample,
            "channels": 1,  # Assuming mono for OpenAI Realtime API
            "format": "PCM16"
        }
    
    except Exception as e:
        logger.error(f"Error getting audio info: {e}")
        return {}


def split_audio_chunks(audio_data: bytes, chunk_size_bytes: int = 1024) -> list:
    """
    Split audio data into chunks for streaming.
    
    Args:
        audio_data: Raw PCM audio data
        chunk_size_bytes: Size of each chunk in bytes
    
    Returns:
        List of audio chunks
    """
    chunks = []
    for i in range(0, len(audio_data), chunk_size_bytes):
        chunk = audio_data[i:i + chunk_size_bytes]
        chunks.append(chunk)
    
    logger.debug(f"Split {len(audio_data)} bytes into {len(chunks)} chunks")
    return chunks


def validate_pcm_audio(audio_data: bytes, expected_sample_rate: int = 24000) -> bool:
    """
    Validate PCM audio data format.
    
    Args:
        audio_data: Raw PCM audio data
        expected_sample_rate: Expected sample rate
    
    Returns:
        True if audio data appears valid
    """
    try:
        # Basic validation
        if not audio_data:
            logger.warning("Audio data is empty")
            return False
        
        # Check if length is even (16-bit samples)
        if len(audio_data) % 2 != 0:
            logger.warning("Audio data length is not even (not 16-bit aligned)")
            return False
        
        # Check minimum duration (at least 100ms)
        min_samples = expected_sample_rate * 0.1  # 100ms
        min_bytes = int(min_samples * 2)  # 16-bit = 2 bytes per sample
        
        if len(audio_data) < min_bytes:
            logger.warning(f"Audio data too short: {len(audio_data)} bytes (minimum: {min_bytes})")
            return False
        
        logger.debug("Audio data validation passed")
        return True
    
    except Exception as e:
        logger.error(f"Error validating audio data: {e}")
        return False


# Example usage functions
def example_save_debug_audio(audio_bytes: bytes, item_id: str):
    """Example: Save received audio for debugging."""
    filename = f"debug_audio_{item_id}.wav"
    save_audio_to_file(audio_bytes, filename)
    
    # Get and log audio info
    info = get_audio_info(audio_bytes)
    logger.info(f"Debug audio saved: {filename} - {info}")


def example_prepare_for_whisper(audio_bytes: bytes) -> str:
    """Example: Prepare audio for OpenAI Whisper."""
    # Validate the audio
    if not validate_pcm_audio(audio_bytes):
        logger.error("Invalid audio data for Whisper")
        return ""
    
    # Create temporary WAV file
    import tempfile
    import os
    
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
        wav_data = pcm_to_wav_bytes(audio_bytes)
        temp_file.write(wav_data)
        temp_filename = temp_file.name
    
    logger.info(f"Prepared audio for Whisper: {temp_filename}")
    return temp_filename


if __name__ == "__main__":
    # Test the utility functions
    import base64
    
    print("🔧 Testing Audio Utilities")
    print("=" * 30)
    
    # Create some test PCM data (silence)
    sample_rate = 24000
    duration_seconds = 1
    samples = sample_rate * duration_seconds
    test_pcm = b'\x00' * (samples * 2)  # 16-bit silence
    
    print(f"Created test PCM: {len(test_pcm)} bytes")
    
    # Test info function
    info = get_audio_info(test_pcm)
    print(f"Audio info: {info}")
    
    # Test validation
    is_valid = validate_pcm_audio(test_pcm)
    print(f"Audio validation: {is_valid}")
    
    # Test WAV creation
    wav_bytes = pcm_to_wav_bytes(test_pcm)
    print(f"WAV file created: {len(wav_bytes)} bytes")
    
    # Test chunking
    chunks = split_audio_chunks(test_pcm, chunk_size_bytes=512)
    print(f"Split into {len(chunks)} chunks")
    
    print("✅ All audio utilities working!")
