from flask import Flask, render_template, Response
import threading
import tracking
import json
import uuid
import asyncio
import websockets
import time
import ctypes

user32 = ctypes.windll.user32

VK_MEDIA_PLAY_PAUSE = 0xB3
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
def media_key(key):
    user32.keybd_event(key, 0, 0, 0)
    user32.keybd_event(key, 0, 2, 0)

app = Flask(__name__)

TrackingObj: dict[str, tracking.Tracking] = {}

@app.get("/")
def dashboard():
    
    return render_template("index.html")

@app.get("/scanmacs")
def scan_macs():
    devices = tracking.scan_devices()
    return Response(json.dumps(devices), 200, content_type="application/json")



@app.get("/connect/<addr>/")
def connect_earbuds(addr):
    tracking_uuid = str(uuid.uuid4())
    TrackingObj[tracking_uuid] = tracking.Tracking()
    try:
        TrackingObj[tracking_uuid].connect(addr)
        return Response(json.dumps({"message":"Connected successfully", "api_id": tracking_uuid}),200, content_type="application/json")
    except Exception as e:
        return Response(json.dumps({"message":"Failed to connect to device", "api_id": None, "details":str(e)}), 500, content_type="application/json")

@app.get("/disconnect/<tracking_uuid>")
def disconnect_earbuds(tracking_uuid):
    try:
        TrackingObj[tracking_uuid].disconnect()
        return Response(json.dumps({"message":"Disconnected successfully"}),200, content_type="application/json")
    except Exception as e:
        return Response(json.dumps({"message":"Failed to disconnect from device", "api_id": None, "details":str(e)}), 500, content_type="application/json")

client_verified_auth = ""
right_flag = False
last_right_flag = False
right_flag_count = 0
left_flag = False
last_left_flag = False
left_flag_count = 0
last_time = time.time()
THRESHOLD = 30
async def handler(websocket):
    global client_verified_auth, right_flag, left_flag, last_left_flag, last_right_flag, right_flag_count, left_flag_count, last_time, THRESHOLD
    async for message in websocket:
        if "auth - " in message:
            message = message.replace("auth - ", "")
            print("received auth", message)
            client_verified_auth = message
            break
    while True:
        if client_verified_auth != "":
            try:
                data = TrackingObj[client_verified_auth].get_roll_pitch_yaw()
                if(data["yaw"] > THRESHOLD):
                    # print("Head Moved Left")
                    right_flag = False
                    left_flag = True
                    last_time = time.time()
                elif(data["yaw"] < -THRESHOLD):
                    # print("Head Moved Right")
                    left_flag = False
                    right_flag = True
                    last_time = time.time()
                else:
                    left_flag = False
                    right_flag = False
                if time.time() - last_time > 0.5:
                    last_left_flag = False
                    left_flag = False
                    right_flag = False
                    last_right_flag = False
                    right_flag_count = 0
                    left_flag_count = 0
                if right_flag == True and last_right_flag == False:
                    right_flag_count += 1
                    last_right_flag = True
                elif right_flag == False:
                    last_right_flag = False

                if left_flag == True and last_left_flag == False:
                    left_flag_count += 1
                    last_left_flag = True
                elif left_flag == False:
                    last_left_flag = False

                if right_flag_count >= 2:
                    media_key(VK_MEDIA_NEXT_TRACK)
                    print("Next Song")
                    right_flag_count = -1
                    last_right_flag = False
                if left_flag_count >= 2:
                    media_key(VK_MEDIA_PREV_TRACK)
                    print("Previous Song")
                    left_flag_count = -1
                    last_left_flag = False
                print("\t\t" + str(left_flag_count) + "\t\t" + str(right_flag_count))
                converted = json.dumps(data)
                print(converted)
                await websocket.send(converted)
            except:
                pass
        # Send updates 30 times per second
        await asyncio.sleep(1 / 240)
async def main():
    async with websockets.serve(handler, "0.0.0.0", 81):
        print("WebSocket server running at ws://0.0.0.0:81")
        await asyncio.Future()

if __name__ == "__main__":
    def start_ws():
        asyncio.run(main())
    threading.Thread(target=start_ws, daemon=True).start()
    print("Starting webserver")
    app.run(debug=False, host='0.0.0.0', port=80)
