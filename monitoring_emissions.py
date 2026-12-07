from flask import Flask,request,jsonify,Response, make_response,g
from flask_cors import CORS
import requests
from codecarbon import EmissionsTracker
import os
from uuid import uuid4
from database_operations import *


app = Flask(__name__)
CORS(app)

VLLM_URL = "http://localhost:8000/v1"
PUBLIC_ENDPOINTS = {"login", "static", "health"}

@app.route("/Sig-AI/health",methods=["POST"])
def health_check():
    return jsonify({"status":"ok"}),200


def set_cookie(resp, token):
    resp.set_cookie(
        "sig-ai-sess",
        token,
        secure=True,
        httponly = True,
        path = "/"
    )


@app.route("/Sig-AI/Signin",methods=["POST"])
def sign_in():
    api_key = request.headers.get("Authorization-API-Key", "")
    username = request.headers.get("Authorization-Name","")
    if validate_user(api_key) == 0:
        return jsonify(error = "Invalid Username or API key")
    token = create_session(username)
    resp = make_response(jsonify(ok=True))
    set_cookie(resp,token)
    return resp

@app.route("/Sig-AI/Signup", methods=["POST"])
def sign_up():
    username = request.headers.get("Authorization-Name","")
    project = request.headers.get("X-Project-Name")
    resp = create_user(username, project)
    if resp[0] == 0:
        return jsonify(error = f"Something went wrong : {resp[1]}")
    return jsonify(ok=True)



@app.before_request
def require_login():
    g.user_id = None
    token = request.cookies.get("sig_ai_session")

    if token:
        user_name = get_session(token)
        g.user_name = user_name
    if request.endpoint in PUBLIC_ENDPOINTS:
        return None                     # carry on to the route

    if g.user_id is None:
        resp = jsonify(error="login again")
        resp.status_code = 401
        if token:                       # cookie was there but expired or invalid: remove it
            resp.delete_cookie("sig_ai_session", path="/", secure=True, samesite="Lax")
        return resp                     # stops here, the route never runs

    return None 
    

@app.route("/inferrence/submit/<path:path>",methods = ["POST","GET","PUT"])
def submit_api_request(path):

    url = f"{VLLM_URL}/{path}"

    track = path.startswith(("chat","responses"))
    if track:
        project_name = request.headers.get("X-Project-Name","default_project")


        print(f"Making project dir  {project_name}")
        output_dir =  f"emissions_dir/{project_name}"
        os.makedirs(output_dir,exist_ok=True)
        tracker = EmissionsTracker(project_name=project_name,save_to_file=True, output_dir=output_dir,
                                output_file=f"{project_name}_{str(uuid4())}")
        print(f"Starting to track usage for {project_name}")
        tracker.start()
    try:
        response = requests.request(
            method = request.method,
            url = url,
            headers= request.headers,
            params= request.args,
            data = request.get_data(),
            timeout=None
        )
    finally:
        if track:
            tracker.stop()
    return jsonify(response.json()),response.status_code


if __name__ == "__main__":

    try:
        response =  requests.post("http://localhost:8000/inference/heath")
        if response.status_code == 200:
            print("Server already running")
        else:
            print("Starting server")
            app.run(host="0.0.0.0",port=8001)
    except Exception as e:
        print("Starting server")
        app.run(host="0.0.0.0",port=8001)

