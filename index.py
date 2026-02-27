from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import JSONResponse
import httpx
import proto.JoinClan_pb2 as JoinClan_pb2
from google.protobuf.json_format import MessageToDict
import json
import urllib3
import base64
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
KEY = base64.b64decode('WWcmdGMlREV1aDYlWmNeOA==')
IV = base64.b64decode('Nm95WkRyMjJFM3ljaGpNJQ==')

app = FastAPI(title="Clan Info API", description="Get clan information by clan ID")

def encode_varint(value):
    result = bytearray()
    while value > 0x7f:
        result.append((value & 0x7f) | 0x80)
        value >>= 7
    result.append(value & 0x7f)
    return bytes(result)

def encrypt_protobuf(data):
    cipher = Cipher(algorithms.AES(KEY), modes.CBC(IV), backend=default_backend())
    encryptor = cipher.encryptor()
    pad_length = 16 - (len(data) % 16)
    padded_data = data + bytes([pad_length] * pad_length)
    return encryptor.update(padded_data) + encryptor.finalize()

def parse_json_fields(data):
    for field in ['misc', 'vice_captains']:
        if field in data and data[field]:
            try:
                data[field] = json.loads(data[field])
            except:
                pass
    return data


@app.get("/joinclan")
async def join_clan(jwt: str = Query(...), clanid: str = Query(...)):
    try:
        clan_id = int(clanid)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid clan_id format")

    request = JoinClan_pb2.CSJoinClanReq()
    request.clan_id = clan_id
    
    protobuf_data = request.SerializeToString()
    encrypted_data = encrypt_protobuf(protobuf_data)
    
    headers = {
        "Authorization": f"Bearer {jwt}",
        "X-Unity-Version": "2018.4.11f1",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB52",
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; SM-G998B Build/SP1A.210812.016)",
        "Accept-Encoding": "gzip",
        "Connection": "Keep-Alive",
        "Host": "clientbp.ggblueshark.com"
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"https://clientbp.ggblueshark.com/RequestJoinClan",
            headers=headers,
            content=encrypted_data
        )
        
        if response.status_code != 200:
            error_msg = response.text[:200] if response.text else "Unknown error"
            if "BR_CLAN_TOO_MANY_UNDEALT_REQUESTS" in error_msg:
                raise HTTPException(status_code=400, detail="Clan member full or too many pending requests")
            if "BR_CLAN_ACCOUNT_LEVEL_NOT_ENOUGH" in error_msg:
                raise HTTPException(status_code=400, detail="Your level or rank has not met the auto-entry criteria of this guild")
            if "BR_CLAN_ALREADY_IN_OTHER_CLAN" in error_msg:
                raise HTTPException(status_code=400, detail="You are already in a guild")
            raise HTTPException(status_code=response.status_code, detail=f"Server error: {error_msg}")
        
        return JSONResponse(content={"success": True, "message": "Join request sent", "response": response.text})


@app.get("/")
async def root():
    return {
        "message": "Clan Info API",
        "endpoints": {
            "/joinclan": "Join clan - ?jwt=TOKEN&clanid=CLAN_ID",
        }
    }

