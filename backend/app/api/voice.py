from fastapi import APIRouter, Depends, HTTPException, Body
from aiortc import RTCPeerConnection, RTCSessionDescription
from app.api.auth_deps import get_current_active_user
from app.models.user import User
from app.services.voice.audio_track import VoiceAssistantTrack
import uuid
import json

router = APIRouter()

# Global set to keep track of connections
pcs = set()

@router.post("/offer")
async def offer(
    offer_data: dict = Body(...),
    current_user: User = Depends(get_current_active_user)
):
    """
    WebRTC SDP offer negotiation endpoint.
    """
    offer_sdp = offer_data.get("sdp")
    offer_type = offer_data.get("type")
    
    if not offer_sdp or not offer_type:
        raise HTTPException(status_code=400, detail="Missing SDP or type")

    pc = RTCPeerConnection()
    pc_id = f"PeerConnection-{uuid.uuid4()}"
    pcs.add(pc)

    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        print(f"[{pc_id}] Connection state is {pc.connectionState}")
        if pc.connectionState == "failed" or pc.connectionState == "closed":
            pcs.discard(pc)

    @pc.on("track")
    def on_track(track):
        print(f"[{pc_id}] Track {track.kind} received")
        if track.kind == "audio":
            # Wrap the incoming track with our custom VoiceAssistantTrack
            # which will process incoming audio and yield outgoing TTS audio
            assistant_track = VoiceAssistantTrack(track, current_user.id)
            pc.addTrack(assistant_track)

    # Handle the offer
    offer = RTCSessionDescription(sdp=offer_sdp, type=offer_type)
    await pc.setRemoteDescription(offer)
    
    # Create answer
    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return {
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type
    }

# Ensure connections are closed cleanly on shutdown (usually handled in lifespan in main.py)
async def cleanup_webrtc():
    coros = [pc.close() for pc in pcs]
    import asyncio
    await asyncio.gather(*coros)
    pcs.clear()
