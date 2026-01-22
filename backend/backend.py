# sudo apt install default-libmysqlclient-dev build-essential pkg-config
# sudo apt install libmysqlclient21 libmysqlclient-dev
# python pip install flask flask_mysqldb argon2-cffi flask_cors
# pip install bleach typesense pillow cryptography

from functools import wraps
from flask import Flask, render_template, request, jsonify, g
from flask_mysqldb import MySQL
import MySQLdb
from MySQLdb import IntegrityError, OperationalError
import MySQLdb.cursors
from PIL import Image
import io
import base64
import uuid
import re
import time
import string
import secrets
import bleach
import requests
from werkzeug.datastructures import CombinedMultiDict
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from flask_cors import CORS
import logging
import configparser

ph = PasswordHasher()
key = Fernet.generate_key()
cipher = Fernet(key)

DEBUG_MODE = True
app = Flask(__name__)
if DEBUG_MODE:
    CORS(app)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


config = configparser.ConfigParser()
config.read("config.ini")


app.config['MYSQL_HOST'] = config['database']['mysql_host']
app.config['MYSQL_USER'] = config['database']['mysql_user']
app.config['MYSQL_PASSWORD'] = config['database']['mysql_password']
app.config['MYSQL_DB'] = config['database']['mysql_db']
app.config['MYSQL_CHARSET'] = 'utf8mb4'
mysql = MySQL(app)


import typesense
client = typesense.Client({
    'nodes': [{
        'host': 'localhost',
        'port': 8108,
        'protocol': 'http'
    }],
    'api_key': config['typesense']['typesense_key'],
    'connection_timeout_seconds': 2
})



API_PATH = config['app']['api_path']


# Annoying image business

def create_thumbnail_blob(image, sizes = (128, 128), quality=75) -> str:
    image = image.resize(sizes)
    # .save has cool options so we need to use a stream
    buffer = io.BytesIO()
    image.save(buffer, 'WEBP', quality=quality)
    image_bytes = buffer.getvalue()
    image_base64 = base64.b64encode(image_bytes).decode()
    return image_base64


def image_crop(image):
    image_size = image.size
    if image_size[0] < image_size[1]:
        diff = image_size[1] - image_size[0]
        left = 0
        right = image_size[0]
        upper = diff/2
        lower = diff/2 + image_size[0]
    
    else:
        diff = image_size[0] - image_size[1]
        left = diff/2
        right = diff/2 + image_size[1]
        upper = 0
        lower = image_size[1]
    
    return image.crop((left, upper, right, lower))


MAX_IMAGE_SIZE = 4 * 1024 * 1024
UPLOAD_FOLDER = config['app']['image_folder']
UPLOAD_FOLDER_URL = config['app']['image_url']
DEFAULT_PROFILE_PICTURE_HANDLE = 'default_profile_picture.webp'
DEFAULT_PROFILE_PICTURE_BLOB = create_thumbnail_blob(image_crop(Image.open(UPLOAD_FOLDER + DEFAULT_PROFILE_PICTURE_HANDLE)))


def generate_url_safe_string(n):
    url_safe_chars = string.ascii_letters + string.digits
    return ''.join(secrets.choice(url_safe_chars) for _ in range(n))


def generate_unique_image_filename():
    # there is a tiny chance that the generated filename will not be unique
    # but this is so unlikely I will ignore it
    unique_filename = f"{uuid.uuid4().hex}.webp"
    return unique_filename


def require_session_hard(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Missing or invalid Authorization header'}), 401

        token = auth_header.split(' ')[1]

        if not token:
            return jsonify({'error': 'Missing token'}), 401

        try:
            cursor = mysql.connection.cursor()
            cursor.execute("SELECT user_id FROM Sessions WHERE token = %s;", (token,))
            result = cursor.fetchone()
            cursor.close()
            mysql.connection.commit()

            if result is None:
                return jsonify({'error': 'Invalid session token'}), 401

            # Save user id and current session token for later usage
            g.user_id = result[0]
            g.token = token

        except Exception as e:
            error_details = str(e) if DEBUG_MODE else ""
            return jsonify({'error': 'Internal server error', 'details': error_details}), 500

        return f(*args, **kwargs)
    return decorated_function


def require_session_soft(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            g.user_id = 0
            return f(*args, **kwargs)

        token = auth_header.split(' ')[1]

        if not token:
            return jsonify({'error': 'Missing token'}), 401

        try:
            cursor = mysql.connection.cursor()
            cursor.execute("SELECT user_id FROM Sessions WHERE token = %s;", (token,))
            result = cursor.fetchone()
            cursor.close()
            mysql.connection.commit()

            if result is None:
                return jsonify({'error': 'Invalid session token'}), 401

            # Save user id and current session token for later usage
            g.user_id = result[0]
            g.token = token

        except Exception as e:
            error_details = str(e) if DEBUG_MODE else ""
            return jsonify({'error': 'Internal server error', 'details': error_details}), 500

        return f(*args, **kwargs)
    return decorated_function


def create_session(user_id: int) -> str: # we assume it never fails
    cursor = mysql.connection.cursor()
    token = uuid.uuid4().hex
    cursor.execute('''INSERT INTO Sessions (token, user_id)
                    VALUES (%s, %s);''',
                    (token, user_id))
    mysql.connection.commit()
    cursor.close()
    return token


DISCORD_API_ENDPOINT = config['discord']['discord_api_endpoint']
DISCORD_CLIENT_ID = config['discord']['discord_client_id']
DISCORD_CLIENT_SECRET = config['discord']['discord_client_secret']
DISCORD_REDIRECT_URI = config['discord']['discord_redirect_url']

@app.route(f'{API_PATH}/oauth2/discord', methods = ['GET'])
def oauth2_discord():
    discord_code = request.args.get('discord_code', None)
    if not discord_code:
        return jsonify({'error': 'Missing discord code'}), 400

    # Get user data
    data = {'grant_type': 'authorization_code', 'code': discord_code, 'redirect_uri': DISCORD_REDIRECT_URI}
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    r = requests.post('%s/oauth2/token' % DISCORD_API_ENDPOINT, data=data, headers=headers, auth=(DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET))
    try:
        r.raise_for_status()
    except:
        return jsonify({'error': 'Invalid discord code'}), 400
    discord_token = r.json().get('access_token', '')
    user_data = requests.get("https://discord.com/api/users/@me", headers={"Authorization": f"Bearer {discord_token}"}).json()

    cursor = mysql.connection.cursor()
    cursor.execute('SELECT user_id FROM DiscordOAUTH2 WHERE discord_id = %s', (user_data.get('id', ''),))
    result = cursor.fetchone()
    if result:
        cursor.close()
        return jsonify({'token': create_session(result[0])}), 200
    cursor.close()
    discord_token_bytes = discord_token.encode()
    encripted_discord_token = cipher.encrypt(discord_token_bytes).decode()
    discord_user = {
        'user_handle': user_data.get('username'),
        'username': user_data.get('global_name'),
        'avatar_url': f'https://cdn.discordapp.com/avatars/{user_data.get('id')}/{user_data.get('avatar')}.webp',
        'encripted_discord_token': encripted_discord_token
    }
    return jsonify(discord_user), 200


ROBLOX_API_ENDPOINT = config['roblox']['roblox_api_endpoint']
ROBLOX_CLIENT_ID = config['roblox']['roblox_client_id']
ROBLOX_CLIENT_SECRET = config['roblox']['roblox_client_secret']
ROBLOX_REDIRECT_URI = config['roblox']['roblox_redirect_url']

@app.route(f'{API_PATH}/oauth2/roblox', methods = ['GET'])
def oauth2_roblox():
    roblox_code = request.args.get('roblox_code', None)
    if not roblox_code:
        return jsonify({'error': 'Missing roblox code'}), 400

    # Get user data
    data = {'grant_type': 'authorization_code', 'code': roblox_code, 'client_id': ROBLOX_CLIENT_ID, 'client_secret': ROBLOX_CLIENT_SECRET}
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    r = requests.post('%s/v1/token' % ROBLOX_API_ENDPOINT, data=data, headers=headers)
    try:
        r.raise_for_status()
    except:
        return jsonify({'error': 'Invalid roblox code'}), 400
    roblox_token = r.json().get('access_token', '')
    user_data = requests.get(f"{ROBLOX_API_ENDPOINT}/v1/userinfo", headers={"Authorization": f"Bearer {roblox_token}"}).json()

    cursor = mysql.connection.cursor()
    cursor.execute('SELECT user_id FROM RobloxOAUTH2 WHERE roblox_sub = %s', (user_data.get('sub', ''),))
    result = cursor.fetchone()
    if result:
        cursor.close()
        return jsonify({'token': create_session(result[0])}), 200
    cursor.close()
    roblox_token_bytes = roblox_token.encode()
    encripted_roblox_token = cipher.encrypt(roblox_token_bytes).decode()
    roblox_user = {
        'user_handle': user_data.get('name'),
        'username': user_data.get('preferred_username'),
        'avatar_url': user_data.get('picture'),
        'encripted_roblox_token': encripted_roblox_token
    }
    return jsonify(roblox_user), 200


PAYPAL_API_ENDPOINT = config['paypal']['paypal_api_endpoint']
PAYPAL_CLIENT_ID = config['paypal']['paypal_client_id']
PAYPAL_CLIENT_SECRET = config['paypal']['paypal_client_secret']
PAYPAL_REDIRECT_URI = config['paypal']['paypal_redirect_url']

@app.route(f'{API_PATH}/oauth2/paypal', methods = ['GET'])
def oauth2_paypal():
    paypal_code = request.args.get('paypal_code', None)
    if not paypal_code:
        return jsonify({'error': 'Missing paypal code'}), 400

    # Get user data
    data = {'grant_type': 'authorization_code', 'code': paypal_code}
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    r = requests.post('%s/oauth2/token' % PAYPAL_API_ENDPOINT, data=data, headers=headers, auth=(PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET))
    try:
        r.raise_for_status()
    except:
        return jsonify({'error': 'Invalid paypal code'}), 400
    
    # app.logger.debug("r:")
    # app.logger.debug(r.json())

    paypal_token = r.json().get('access_token', '')
    r = requests.get(f"{PAYPAL_API_ENDPOINT}/identity/openidconnect/userinfo?schema=openid", headers={"Authorization": f"Bearer {paypal_token}"})

    # app.logger.debug("r2:")
    # app.logger.debug(r)

    user_data = r.json()

    # app.logger.debug("user_data:")
    # app.logger.debug(user_data)

    cursor = mysql.connection.cursor()
    cursor.execute('SELECT user_id FROM PayPalOAUTH2 WHERE paypal_sub = %s', (user_data.get('payer_id', ''),))
    result = cursor.fetchone()
    if result:
        cursor.close()
        return jsonify({'token': create_session(result[0])}), 200
    cursor.close()
    paypal_token_bytes = paypal_token.encode()
    encripted_paypal_token = cipher.encrypt(paypal_token_bytes).decode()
    paypal_user = {
        'username': user_data.get('name'),
        'encripted_paypal_token': encripted_paypal_token
    }
    return jsonify(paypal_user), 200


@app.route(f'{API_PATH}/register', methods = ['POST'])
def register():
    
    # Determine content type and parse accordingly
    data = {}
    if request.is_json:
        data = request.get_json()
    elif request.content_type.startswith('multipart/form-data'):
        # Combine form and file data
        data = CombinedMultiDict([request.form, request.files])
    else:
        return jsonify({'error': 'Unsupported Content-Type. Use application/json or multipart/form-data'}), 400
    
    # Input parsing
    # client needs to provide user_handle, username, and password and may provide a profile image as well as bio
    user_handle = data.get('user_handle')
    if not user_handle:
        return jsonify({'error': 'Missing user_handle'}), 400
    if not isinstance(user_handle, str):
        return jsonify({'error': 'user_handle needs to be a string'}), 409
    user_handle = bleach.clean(user_handle.strip(), tags=[], strip=True)
    if not user_handle:
        return jsonify({'error': 'user_handle can\'t be empty'}), 400
    username = data.get('username')
    if not username:
        return jsonify({'error': 'Missing username'}), 400
    if not isinstance(username, str):
        return jsonify({'error': 'username needs to be a string'}), 409
    username = bleach.clean(username.strip(), tags=[], strip=True)
    if not username:
        return jsonify({'error': 'username can\'t be empty'}), 400
    bio = data.get('bio')
    if bio and not isinstance(bio, str):
        return jsonify({'error': 'bio needs to be a string'}), 409
    if bio:
        bio = bleach.clean(bio.strip(), tags=[], strip=True)
    encripted_discord_token = data.get('encripted_discord_token', None)
    encripted_roblox_token = data.get('encripted_roblox_token', None)
    encripted_paypal_token = data.get('encripted_paypal_token', None)
    oauth2_mode = True if (encripted_discord_token or encripted_roblox_token or encripted_paypal_token) else False
    password = data.get('password')
    if not password and not oauth2_mode:
        return jsonify({'error': 'Missing password'}), 400
    if not isinstance(password, str) and not oauth2_mode:
        return jsonify({'error': 'password needs to be a string'}), 409
    password = bleach.clean(password.strip(), tags=[], strip=True)
    if not password and not oauth2_mode:
        return jsonify({'error': 'password can\'t be empty'}), 400

    # Correctness checks
    if not bool(re.match(r'^[A-Za-z0-9_]{3,}$', user_handle)):
        return jsonify({'error': 'Invalid user_handle. It should match the following regex: ^[A-Za-z0-9_]{3,}$'}), 409
    if not bool(re.match(r'^.{1,29}$', username)):
        return jsonify({'error': 'Username too long. It shouldn\'t be longer than 29 characters'}), 409
    if password and not bool(re.match(r'^(?=.*[A-Z])(?=.*[a-z])[A-Za-z\d@$!%*?&]{8,}$', password)):
        return jsonify({'error': r'Weak ahh password. It should match the following regex: ^(?=.*[A-Z])(?=.*[a-z])[A-Za-z\d@$!%*?&]{8,}$'}), 409
    if bio and not bool(re.match(r'^.{1,249}$', bio)):
        return jsonify({'error': 'Bio too long. I ain\'t reading all that'}), 409
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT 1 FROM Users WHERE user_handle = %s', (user_handle,))
    if cursor.fetchone():
        cursor.close()
        return jsonify({'error': 'User handle already taken'}), 409
    
    # Register with discord
    discord_id = None
    if encripted_discord_token:
        try:
            discord_token_bytes = cipher.decrypt(encripted_discord_token.encode())
            discord_token = discord_token_bytes.decode()
        except Exception:
            return jsonify({'error': 'Invalid encripted_discord_token'}), 400
        user_data = requests.get("https://discord.com/api/users/@me", headers={"Authorization": f"Bearer {discord_token}"}).json()
        discord_id = user_data.get('id', '')
        cursor.execute('SELECT discord_id, user_id FROM DiscordOAUTH2 WHERE discord_id = %s', (discord_id,))
        if cursor.fetchone():
            cursor.close()
            return jsonify({'error': 'Discord account already connected'}), 409

    # Register with roblox
    roblox_sub = None
    if encripted_roblox_token:
        try:
            roblox_token_bytes = cipher.decrypt(encripted_roblox_token.encode())
            roblox_token = roblox_token_bytes.decode()
        except Exception:
            return jsonify({'error': 'Invalid encripted_roblox_token'}), 400
        user_data = requests.get(f"{ROBLOX_API_ENDPOINT}/v1/userinfo", headers={"Authorization": f"Bearer {roblox_token}"}).json()
        roblox_sub = user_data.get('sub', '')
        cursor.execute('SELECT roblox_sub, user_id FROM RobloxOAUTH2 WHERE roblox_sub = %s', (roblox_sub,))
        if cursor.fetchone():
            cursor.close()
            return jsonify({'error': 'Roblox account already connected'}), 409

    # Register with paypal
    paypal_sub = None
    if encripted_paypal_token:
        try:
            paypal_token_bytes = cipher.decrypt(encripted_paypal_token.encode())
            paypal_token = paypal_token_bytes.decode()
        except Exception:
            return jsonify({'error': 'Invalid encripted_paypal_token'}), 400
        user_data = requests.get(f"{PAYPAL_API_ENDPOINT}/identity/openidconnect/userinfo?schema=openid", headers={"Authorization": f"Bearer {paypal_token}"}).json()
        paypal_sub = user_data.get('payer_id', '')
        cursor.execute('SELECT paypal_sub, user_id FROM PayPalOAUTH2 WHERE paypal_sub = %s', (paypal_sub,))
        if cursor.fetchone():
            cursor.close()
            return jsonify({'error': 'PayPal account already connected'}), 409

    # Image logic
    profile_picture_handle = DEFAULT_PROFILE_PICTURE_HANDLE
    profile_picture_blob = DEFAULT_PROFILE_PICTURE_BLOB
    if 'photo' in request.files:
        file = request.files['photo']
        f_len = len(file.read())
        print(f_len)
        if f_len > MAX_IMAGE_SIZE:
            cursor.close()
            return jsonify({'error': 'Image too large'}), 413
        file.stream.seek(0)
        try:
            file_stream = file.stream
            image = Image.open(file_stream)
            image.verify() # will throw an exeption if there is any issue with a file
            file_stream.seek(0) # after using image.verify() an image needs to be reloaded for some reason
            image = Image.open(file_stream)
            image = image_crop(image)
            profile_picture_handle = generate_unique_image_filename()
            image.save(UPLOAD_FOLDER + profile_picture_handle, 'WEBP')
            profile_picture_blob = create_thumbnail_blob(image)
        except Exception as e:
            cursor.close()
            app.logger.exception("Image upload failed")
            return jsonify({'error': 'Photo present in the request files is defected'}), 400

    # Creating a user and his session
    generated_password = False
    if not password: # This can happen when we're using oauth2 mode. As the database needs a password we just generate a random one
        password = generate_url_safe_string(32)
        generated_password = True
    password_hash = ph.hash(password)
    cursor.execute('''INSERT INTO Users (user_handle, password_hash, username, profile_picture_id, compressed_picture, bio)
                      VALUES (%s, %s, %s, %s, %s, %s);''',
                      (user_handle, password_hash, username, profile_picture_handle, profile_picture_blob, bio))
    user_id = cursor.lastrowid
    if discord_id:
        cursor.execute('INSERT INTO DiscordOAUTH2 (discord_id, user_id) VALUES (%s, %s);', (discord_id, user_id))
    if roblox_sub:
        cursor.execute('INSERT INTO RobloxOAUTH2 (roblox_sub, user_id) VALUES (%s, %s);', (roblox_sub, user_id))
    if paypal_sub:
        cursor.execute('INSERT INTO PayPalOAUTH2 (paypal_sub, user_id) VALUES (%s, %s);', (paypal_sub, user_id))
    mysql.connection.commit()
    cursor.close()
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT user_id as id, user_id, user_handle, username, bio FROM Users WHERE user_id = %s;", (user_id,))
    row = cursor.fetchone()
    row.update({'id': str(row.get('id'))})
    cursor.close()
    client.collections['users'].documents.create(row)
    if generated_password:
        return jsonify({'token': create_session(user_id), 'password': password}), 200
    return jsonify({'token': create_session(user_id)}), 200


@app.route(f'{API_PATH}/login', methods = ['POST'])
def login():

    # Input parsing
    # client needs to send a user_handle and a password
    if not request.is_json:
        return jsonify({'error': 'Expected application/json'}), 400
    data = request.get_json()
    user_handle = data.get('user_handle')
    if not user_handle:
        return jsonify({'error': 'Missing user_handle'}), 400
    if not isinstance(user_handle, str):
        return jsonify({'error': 'user_handle needs to be a string'}), 409
    user_handle = bleach.clean(user_handle.strip(), tags=[], strip=True)
    if not user_handle:
        return jsonify({'error': 'user_handle must not be empty'}), 400
    password = data.get('password')
    if not password:
        return jsonify({'error': 'Missing password'}), 400
    if not isinstance(password, str):
        return jsonify({'error': 'password needs to be a string'}), 409
    password = bleach.clean(password.strip(), tags=[], strip=True)
    if not password:
        return jsonify({'error': 'password must not be empty'}), 400

    # Correctness checks
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT user_id, password_hash FROM Users WHERE user_handle = %s', (user_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        time.sleep(1)
        return jsonify({'error': 'Invalid credentials'}), 401
    
    # Checking the password
    user_id, password_hash = result
    try:
        ph.verify(password_hash, password)
        return jsonify({'token': create_session(user_id)}), 200
    except VerifyMismatchError:
        cursor.close()
        time.sleep(1)
        return jsonify({'error': 'Invalid credentials'}), 401


@app.route(f'{API_PATH}/logout', methods = ['POST'])
@require_session_hard
def logout():
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM Sessions WHERE token = %s;", (g.token,))
    mysql.connection.commit()
    cursor.close()
    return jsonify({'message': f'Logged out successfully'}), 200


@app.route(f'{API_PATH}/account', methods = ['PATCH'])
@require_session_hard
def account_update():

    # Input parsing
    # the client may pass a username, bio, image or a new password
    # if passing a new password he will also need to pass the current one
    username = None
    bio = None
    new_password = None
    current_password = None
    if request.is_json:
        data = request.get_json()
    elif request.content_type.startswith('multipart/form-data'):
        data = CombinedMultiDict([request.form, request.files])
    else:
        return jsonify({'error': 'Unsupported Content-Type. Use application/json or multipart/form-data'}), 400
    username = data.get('username')
    if username and not isinstance(username, str):
        return jsonify({'error': 'username needs to be a string'}), 409
    if username:
        username = bleach.clean(username.strip(), tags=[], strip=True)
    bio = data.get('bio')
    if bio and not isinstance(bio, str):
        return jsonify({'error': 'bio needs to be a string'}), 409
    if bio:
        bio = bleach.clean(bio.strip(), tags=[], strip=True)
    new_password = data.get('new_password')
    if new_password:
        if not isinstance(new_password, str):
            return jsonify({'error': 'new_password needs to be a string'}), 409
        new_password = bleach.clean(new_password.strip(), tags=[], strip=True)
        current_password = data.get('current_password')
        if not current_password:
            return jsonify({'error': 'Missing current_password'}), 400
        if not isinstance(current_password, str):
            return jsonify({'error': 'current_password needs to be a string'}), 409
    
    # Correctness checks
    if username and not bool(re.match(r'^.{1,29}$', username)):
        return jsonify({'error': 'Username too long. It shouldn\'t be longer than 29 characters'}), 409
    if new_password and not bool(re.match(r'^(?=.*[A-Z])(?=.*[a-z])[A-Za-z\d@$!%*?&]{8,}$', new_password)):
        return jsonify({'error': r'Weak ahh password. It should match the following regex: ^(?=.*[A-Z])(?=.*[a-z])[A-Za-z\d@$!%*?&]{8,}$'}), 409
    if bio and not bool(re.match(r'^.{1,249}$', bio)):
        return jsonify({'error': 'Bio too long. I ain\'t reading all that'}), 409
    cursor = mysql.connection.cursor()
    if new_password:
        cursor.execute('SELECT password_hash FROM Users WHERE user_id = %s', (g.user_id,))
        password_hash, = cursor.fetchone()
        try:
            ph.verify(password_hash, current_password)
        except VerifyMismatchError:
            cursor.close()
            time.sleep(1)
            return jsonify({'error': 'Invalid current_password'}), 401
    
    # Image logic
    profile_picture_handle = None
    profile_picture_blob = None
    if 'photo' in request.files:
        file = request.files['photo']
        if len(file.read()) > MAX_IMAGE_SIZE:
            cursor.close()
            return jsonify({'error': 'Image too large'}), 413
        file.stream.seek(0)
        try:
            file_stream = file.stream
            image = Image.open(file_stream)
            image.verify() # will throw an exeption if there is any issue with a file
            file_stream.seek(0) # after using image.verify() an image needs to be reloaded for some reason
            image = Image.open(file_stream)
            image = image_crop(image)
            profile_picture_handle = generate_unique_image_filename()
            image.save(UPLOAD_FOLDER + profile_picture_handle, 'WEBP')
            profile_picture_blob = create_thumbnail_blob(image)
        except Exception as e:
            cursor.close()
            app.logger.exception("Image upload failed")
            return jsonify({'error': 'Photo present in the request files is defected'}), 400
    
    # Contructing new user object
    # as the endpoint returns an updated user object requiring every user atribute anyway then we can just fetch it first
    # and UPDATE all the entries even if those that haven't changed
    cursor.execute("""SELECT user_handle, password_hash, username, profile_picture_id, compressed_picture, bio, following_count, followers_count, posts_count
                      FROM Users
                      WHERE user_id = %s;""",
                      (g.user_id,))
    final_user_handle, final_password_hash, final_username, final_profile_picture_handle,\
        final_profile_picture_blob, final_bio, final_following_count, final_followers_count, final_posts_count = cursor.fetchone()
    if username:
        final_username = username
    if profile_picture_handle:
        final_profile_picture_handle = profile_picture_handle
        final_profile_picture_blob = profile_picture_blob
    if bio:
        final_bio = bio
    if new_password:
        final_password_hash = ph.hash(new_password)

    # Execution
    cursor.execute("""UPDATE Users
                      SET password_hash = %s, username = %s, profile_picture_id = %s, compressed_picture = %s, bio = %s
                      WHERE user_id = %s;""",
                      (final_password_hash, final_username, final_profile_picture_handle, final_profile_picture_blob, final_bio, g.user_id))
    if new_password: # changing the password logs all other sessions out for security reasons
        cursor.execute("DELETE FROM Sessions WHERE user_id = %s AND token != %s;", (g.user_id, g.token))
    mysql.connection.commit()
    cursor.close()
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT user_id as id, username, bio FROM Users WHERE user_id = %s;", (g.user_id,))
    row = cursor.fetchone()
    row.update({'id': str(row.get('id'))})
    cursor.close()
    client.collections['users'].documents[row.get('id')].update(row)
    return jsonify({
        'user_handle': final_user_handle,
        'username': final_username,
        'profile_picture_url': UPLOAD_FOLDER_URL + final_profile_picture_handle,
        'compressed_picture': final_profile_picture_blob,
        'bio': final_bio,
        'followed': False, # we can't follow ourselves
        'following_count': final_following_count,
        'followers_count': final_followers_count,
        'posts_count': final_posts_count
    }), 200


@app.route(f'{API_PATH}/account', methods = ['DELETE'])
@require_session_hard
def account_delete():

    # Input parsing
    # user needs to provide password for account deletion
    if not request.is_json:
        return jsonify({'error': 'Expected application/json'}), 400
    data = request.get_json()
    password = data.get('password')
    if not password:
        return jsonify({'error': 'Missing password'}), 400
    if not isinstance(password, str):
        return jsonify({'error': 'password needs to be a string'}), 409
    password = bleach.clean(password.strip(), tags=[], strip=True)
    if not password:
        return jsonify({'error': 'password must not be empty'}), 400

    # Correctness checks
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT password_hash FROM Users WHERE user_id = %s', (g.user_id,))
    password_hash, = cursor.fetchone()
    try:
        ph.verify(password_hash, password)
    except VerifyMismatchError:
        cursor.close()
        time.sleep(1)
        return jsonify({'error': 'Invalid password'}), 401

    # Deletion
    cursor.close()
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT user_id as id, username, bio FROM Users WHERE user_id = %s;", (g.user_id,))
    user_id = cursor.fetchone().get('id')
    cursor.close()
    client.collections['users'].documents[str(user_id)].delete()
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM Users WHERE user_id = %s;", (g.user_id,))
    mysql.connection.commit()
    cursor.close()
    return jsonify({'message': 'Account successfully deleted'}), 200


@app.route(f'{API_PATH}/me', methods = ['GET'])
@require_session_hard
def me_get():

    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT user_handle, username, profile_picture_id, compressed_picture, bio, following_count, followers_count, posts_count
                      FROM Users
                      WHERE user_id = %s;""",
                      (g.user_id,))
    user_handle, username, profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = cursor.fetchone()
    cursor.close()
    return jsonify({
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': False, # we can't follow ourselves
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }), 200


@app.route(f'{API_PATH}/users/<string:user_handle>', methods = ['GET'])
@require_session_soft
def user_get(user_handle):
    
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT user_handle, username, profile_picture_id, compressed_picture, bio, following_count, followers_count, posts_count
                      FROM Users
                      WHERE user_handle = %s;""",
                      (user_handle,))
    result = cursor.fetchone()
    if not result:
        return jsonify({"error": "User not found"}), 404
    user_handle, username, profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = result
    cursor.execute("""SELECT 1
                      FROM Users followees
                      JOIN Follows follows ON followees.user_id = follows.followee_id
                      WHERE follows.follower_id = %s AND followees.user_handle = %s;""",
                      (g.user_id, user_handle))
    followed = bool(cursor.fetchone())
    cursor.close()
    return jsonify({
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': followed,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }), 200


def get_pagination_arguments():
    limit = request.args.get('limit', 20, type=int)
    if limit == 400:
        return jsonify({'error': 'Limit of 400 is strictly prohibited'}), 400
    max(min(1, limit), 100)
    pagination_cursor = 2**63 - 1
    pagination_cursor_string = request.args.get('cursor', None, type=str)
    if pagination_cursor_string:
        try:
            decrypted_cursor_bytes = cipher.decrypt(pagination_cursor_string)
            pagination_cursor = int(decrypted_cursor_bytes.decode())
        except Exception:
            return jsonify({'error': 'Invalid pagination cursor'}), 400
    return pagination_cursor, limit 


@app.route(f'{API_PATH}/users/<string:user_handle>/following', methods = ['GET'])
@require_session_soft
def following_get(user_handle):

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit

    # Correctness checks
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT 1 FROM Users WHERE user_handle = %s', (user_handle,))
    if not cursor.fetchone():
        cursor.close()
        return jsonify({'error': 'User not found'}), 404

    # Execution
    cursor.execute("""SELECT follows.follow_id, followees.user_id, followees.user_handle, followees.username, followees.profile_picture_id,
                      followees.compressed_picture, followees.bio, followees.following_count, followees.followers_count, followees.posts_count
                      FROM Users followers
                      JOIN Follows follows ON followers.user_id = follows.follower_id
                      JOIN Users followees ON followees.user_id = follows.followee_id
                      WHERE followers.user_handle = %s AND follows.follow_id < %s
                      ORDER BY follows.follow_id DESC
                      LIMIT %s;""",
                      (user_handle, pagination_cursor, limit))
    raw_users = cursor.fetchall()

    # Response construction
    followee_ids = [row[1] for row in raw_users]
    paste_list = ', '.join(['%s'] * len(followee_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + followee_ids))
        followed_set = {row[0] for row in cursor.fetchall()}
    cursor.close()
    new_pagination_cursor = None
    users = []
    for raw_user in raw_users:
        new_pagination_cursor = raw_user[0]
        users.append({
            'user_handle': raw_user[2],
            'username': raw_user[3],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_user[4],
            'compressed_picture': raw_user[5],
            'bio': raw_user[6],
            'followed': raw_user[1] in followed_set,
            'following_count': raw_user[7],
            'followers_count': raw_user[8],
            'posts_count': raw_user[9]
        })
    if not new_pagination_cursor:
        return jsonify({'users': users}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'users': users
    }), 200


@app.route(f'{API_PATH}/users/<string:user_handle>/followers', methods = ['GET'])
@require_session_soft
def followers_get(user_handle):

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit

    # Correctness checks
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT 1 FROM Users WHERE user_handle = %s', (user_handle,))
    if not cursor.fetchone():
        cursor.close()
        return jsonify({'error': 'User not found'}), 404

    # Execution
    cursor.execute("""SELECT follows.follow_id, followers.user_id, followers.user_handle, followers.username, followers.profile_picture_id,
                      followers.compressed_picture, followers.bio, followers.following_count, followers.followers_count, followers.posts_count
                      FROM Users followers
                      JOIN Follows follows ON followers.user_id = follows.follower_id
                      JOIN Users followees ON followees.user_id = follows.followee_id
                      WHERE followees.user_handle = %s AND follows.follow_id < %s
                      ORDER BY follows.follow_id DESC
                      LIMIT %s;""",
                      (user_handle, pagination_cursor, limit))
    raw_users = cursor.fetchall()

    # Response construction
    follower_ids = [row[1] for row in raw_users]
    paste_list = ', '.join(['%s'] * len(follower_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list});""",
                        tuple([g.user_id] + follower_ids))
        followed_set = {row[0] for row in cursor.fetchall()}
    cursor.close()
    new_pagination_cursor = None
    users = []
    for raw_user in raw_users:
        new_pagination_cursor = raw_user[0]
        users.append({
            'user_handle': raw_user[2],
            'username': raw_user[3],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_user[4],
            'compressed_picture': raw_user[5],
            'bio': raw_user[6],
            'followed': raw_user[1] in followed_set,
            'following_count': raw_user[7],
            'followers_count': raw_user[8],
            'posts_count': raw_user[9]
        })
    if not new_pagination_cursor:
        return jsonify({'users': users}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'users': users
    }), 200


@app.route(f'{API_PATH}/users/<string:user_handle>/follow', methods = ['POST'])
@require_session_hard
def follow_create(user_handle):

    # Correctness checks
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT user_id FROM Users WHERE user_handle = %s', (user_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'User not found'}), 404
    user_id_to_follow = result[0]
    if user_id_to_follow == g.user_id:
        cursor.close()
        return jsonify({'error': 'You cannot follow yourself'}), 409

    # Execute
    try:
        cursor.execute('INSERT INTO Follows (follower_id, followee_id) VALUES (%s, %s);',
                   (g.user_id, user_id_to_follow))
        mysql.connection.commit()
    except IntegrityError:
        cursor.close()
        return jsonify({'error': 'Already following this user'}), 409

    # Response construction
    cursor.execute("""SELECT user_handle, username, profile_picture_id, compressed_picture, bio, following_count, followers_count, posts_count
                      FROM Users
                      WHERE user_id = %s;""",
                      (user_id_to_follow,))
    result = cursor.fetchone()
    user_handle, username, profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = result
    cursor.close()
    return jsonify({
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': True,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }), 200


@app.route(f'{API_PATH}/users/<string:user_handle>/follow', methods = ['DELETE'])
@require_session_hard
def follow_delete(user_handle):
    
    # Correctness checks
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT user_id FROM Users WHERE user_handle = %s', (user_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'User not found'}), 404
    user_id_to_unfollow = result[0]
    if user_id_to_unfollow == g.user_id:
        cursor.close()
        return jsonify({'error': 'You cannot unfollow yourself'}), 409

    # Execute
    cursor.execute('DELETE FROM Follows WHERE follower_id = %s AND followee_id = %s;',
                  (g.user_id, user_id_to_unfollow))
    affected_rows = cursor.rowcount
    if affected_rows == 0:
        cursor.close()
        return jsonify({'error': 'You are not following this user'}), 409
    mysql.connection.commit()

    # Response construction
    cursor.execute("""SELECT user_handle, username, profile_picture_id, compressed_picture, bio, following_count, followers_count, posts_count
                      FROM Users
                      WHERE user_id = %s;""",
                      (user_id_to_unfollow,))
    result = cursor.fetchone()
    user_handle, username, profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = result
    cursor.close()
    return jsonify({
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': False,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }), 200


@app.route(f'{API_PATH}/posts', methods = ['POST'])
@require_session_hard
def post_create():

    # Content-Type must be multipart/form-data
    if not request.content_type.startswith('multipart/form-data'):
        return jsonify({'error': 'Expected multipart/form-data'}), 400
    
    # Caption logic
    caption = request.form.get('caption', '')
    if not isinstance(caption, str):
        caption = ''
    caption = bleach.clean(caption.strip(), tags=[], strip=True)
    if len(caption) > 2000:
        return jsonify({'error': 'Caption too long. It should not exceed 2000 characters'}), 409
    
    # Image logic
    if 'photo' not in request.files:
        return jsonify({"error": "No selected file"}), 400
    file = request.files['photo']
    if len(file.read()) > MAX_IMAGE_SIZE:
        return jsonify({'error': 'Image too large'}), 413
    file.stream.seek(0)
    try:
        file_stream = file.stream
        image = Image.open(file_stream)
        image.verify() # will throw an exeption if there is any issue with a file
        file_stream.seek(0) # after using image.verify() an image needs to be reloaded for some reason
        image = Image.open(file_stream)
        image = image_crop(image)
        post_image_handle = generate_unique_image_filename()
        image.save(UPLOAD_FOLDER + post_image_handle, 'WEBP')
        post_image_blob = create_thumbnail_blob(image, sizes=(384, 384), quality=20)
    except Exception as e:
        app.logger.exception("Image upload failed")
        return jsonify({'error': 'Photo present in the request files is defected'}), 400

    # Random post_handle
    cursor = mysql.connection.cursor()
    result = True
    while result:
        post_handle = generate_url_safe_string(8)
        cursor.execute('SELECT 1 FROM Posts WHERE post_handle = %s', (post_handle,))
        result = cursor.fetchone()
    
    # Execution
    cursor.execute("""INSERT INTO Posts (post_handle, photo_id, compressed_photo, caption, author_id)
                      VALUES (%s, %s, %s, %s, %s);""",
                      (post_handle, post_image_handle, post_image_blob, caption, g.user_id))
    mysql.connection.commit()

    # Response construction
    # I hate dealing with python timestamps so I'm just gonna retrieve the autogenerated timestamp from just inserted row
    cursor.execute('SELECT timestamp FROM Posts WHERE post_id = %s', (cursor.lastrowid,))
    timestamp, = cursor.fetchone()
    # author is a part of a post object so will have to retrieve it as well
    cursor.execute("""SELECT user_handle, username, profile_picture_id, compressed_picture, bio, following_count, followers_count, posts_count
                      FROM Users
                      WHERE user_id = %s;""",
                      (g.user_id,))
    user_handle, username, profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = cursor.fetchone()
    cursor.close()
    author = {
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': False, # we can't follow ourselves
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }
    return jsonify({
        'post_handle': post_handle,
        'photo_url': UPLOAD_FOLDER_URL + post_image_handle,
        'compressed_photo': post_image_blob,
        'caption': caption,
        'timestamp': timestamp,
        'liked': False,
        'likes_count': 0, # will be 0 right after creation
        'author': author
    }), 200


@app.route(f'{API_PATH}/posts/<string:post_handle>', methods = ['GET'])
@require_session_soft
def post_get(post_handle):
    
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT p.post_id, p.photo_id, p.compressed_photo, p.caption, p.timestamp, p.likes_count, p.author_id,
                          u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Posts p
                      JOIN Users u ON p.author_id = u.user_id
                      WHERE p.post_handle = %s;""", (post_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Post not found'}), 404
    post_id, post_image_handle, post_image_blob, caption, timestamp, likes_count, author_id, user_handle, username, \
        profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = result
    cursor.execute("""SELECT 1
                      FROM Follows
                      WHERE follower_id = %s AND followee_id = %s;""",
                      (g.user_id, author_id))
    followed = bool(cursor.fetchone())
    cursor.execute("""SELECT 1
                      FROM PostLikes
                      WHERE user_id = %s AND post_id = %s;""",
                      (g.user_id, post_id))
    liked = bool(cursor.fetchone())
    cursor.close()
    author = {
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': followed,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }
    return jsonify({
        'post_handle': post_handle,
        'photo_url': UPLOAD_FOLDER_URL + post_image_handle,
        'compressed_photo': post_image_blob,
        'caption': caption,
        'timestamp': timestamp,
        'liked': liked,
        'likes_count': likes_count,
        'author': author
    }), 200


@app.route(f'{API_PATH}/posts/<string:post_handle>', methods = ['DELETE'])
@require_session_hard
def post_delete(post_handle):
    
    # Verifying if the post exists and if it's ours
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT author_id, post_id FROM Posts WHERE post_handle = %s', (post_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Post not found'}), 404
    author_id, post_id = result
    if author_id != g.user_id:
        cursor.close()
        return jsonify({'error': 'You are not allowed to delete this post'}), 403
    
    # Deleting
    cursor.execute('DELETE FROM Posts WHERE post_id = %s;', (post_id,))
    mysql.connection.commit()
    cursor.close()
    return jsonify({'message': 'Post successfully deleted'}), 200


@app.route(f'{API_PATH}/posts/<string:post_handle>/liked', methods = ['GET'])
@require_session_soft
def likes_get(post_handle):

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit
    
    # Checking if post exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT post_id FROM Posts WHERE post_handle = %s', (post_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Post not found'}), 404
    post_id, = result

    # Execution
    cursor.execute("""SELECT l.like_id, u.user_id, u.user_handle, u.username, u.profile_picture_id,
                      u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Users u
                      JOIN PostLikes l ON l.user_id = u.user_id
                      WHERE l.post_id = %s AND l.like_id < %s
                      ORDER BY l.like_id DESC
                      LIMIT %s;""",
                      (post_id, pagination_cursor, limit))
    raw_users = cursor.fetchall()

    # Response construction
    user_ids = [row[1] for row in raw_users]
    paste_list = ', '.join(['%s'] * len(user_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + user_ids))
        followed_set = {row[0] for row in cursor.fetchall()}
    cursor.close()
    new_pagination_cursor = None
    users = []
    for raw_user in raw_users:
        new_pagination_cursor = raw_user[0]
        users.append({
            'user_handle': raw_user[2],
            'username': raw_user[3],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_user[4],
            'compressed_picture': raw_user[5],
            'bio': raw_user[6],
            'followed': raw_user[1] in followed_set,
            'following_count': raw_user[7],
            'followers_count': raw_user[8],
            'posts_count': raw_user[9]
        })
    if not new_pagination_cursor:
        return jsonify({'users': users}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'users': users
    }), 200


@app.route(f'{API_PATH}/posts/<string:post_handle>/like', methods = ['POST'])
@require_session_hard
def like_create(post_handle):

    # Checking if post exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT post_id FROM Posts WHERE post_handle = %s', (post_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Post not found'}), 404
    post_id, = result

    # Adding a like
    try:
        cursor.execute('INSERT INTO PostLikes (user_id, post_id) VALUES (%s, %s);', (g.user_id, post_id))
        mysql.connection.commit()
    except IntegrityError:
        cursor.close()
        return jsonify({'error': 'Already liked this post'}), 409

    # Fetching and returning the post
    cursor.execute("""SELECT p.photo_id, p.compressed_photo, p.caption, p.timestamp, p.likes_count, p.author_id,
                          u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Posts p
                      JOIN Users u ON p.author_id = u.user_id
                      WHERE p.post_id = %s;""", (post_id,))
    result = cursor.fetchone()
    post_image_handle, post_image_blob, caption, timestamp, likes_count, author_id, user_handle, username, \
        profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = result
    cursor.execute("""SELECT 1
                      FROM Follows
                      WHERE follower_id = %s AND followee_id = %s;""",
                      (g.user_id, author_id))
    followed = bool(cursor.fetchone())
    cursor.execute("""SELECT 1
                      FROM PostLikes
                      WHERE user_id = %s AND post_id = %s;""",
                      (g.user_id, post_id))
    liked = bool(cursor.fetchone())
    cursor.close()
    author = {
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': followed,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }
    return jsonify({
        'post_handle': post_handle,
        'photo_url': UPLOAD_FOLDER_URL + post_image_handle,
        'compressed_photo': post_image_blob,
        'caption': caption,
        'timestamp': timestamp,
        'liked': liked,
        'likes_count': likes_count,
        'author': author
    }), 200


@app.route(f'{API_PATH}/posts/<string:post_handle>/like', methods = ['DELETE'])
@require_session_hard
def like_delete(post_handle):
    
    # Checking if post exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT post_id FROM Posts WHERE post_handle = %s', (post_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Post not found'}), 404
    post_id, = result

    # Execute
    cursor.execute('DELETE FROM PostLikes WHERE user_id = %s AND post_id = %s;',
                  (g.user_id, post_id))
    affected_rows = cursor.rowcount
    if affected_rows == 0:
        cursor.close()
        return jsonify({'error': 'You have not liked this post'}), 409
    mysql.connection.commit()

    # Fetching and returning the post
    cursor.execute("""SELECT p.photo_id, p.compressed_photo, p.caption, p.timestamp, p.likes_count, p.author_id,
                          u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Posts p
                      JOIN Users u ON p.author_id = u.user_id
                      WHERE p.post_id = %s;""", (post_id,))
    result = cursor.fetchone()
    post_image_handle, post_image_blob, caption, timestamp, likes_count, author_id, user_handle, username, \
        profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = result
    cursor.execute("""SELECT 1
                      FROM Follows
                      WHERE follower_id = %s AND followee_id = %s;""",
                      (g.user_id, author_id))
    followed = bool(cursor.fetchone())
    cursor.execute("""SELECT 1
                      FROM PostLikes
                      WHERE user_id = %s AND post_id = %s;""",
                      (g.user_id, post_id))
    liked = bool(cursor.fetchone())
    cursor.close()
    author = {
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': followed,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }
    return jsonify({
        'post_handle': post_handle,
        'photo_url': UPLOAD_FOLDER_URL + post_image_handle,
        'compressed_photo': post_image_blob,
        'caption': caption,
        'timestamp': timestamp,
        'liked': liked,
        'likes_count': likes_count,
        'author': author
    }), 200


@app.route(f'{API_PATH}/posts/<string:post_handle>/comments', methods = ['GET'])
@require_session_soft
def comments_get(post_handle):

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit
    
    # Checking if post exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT post_id FROM Posts WHERE post_handle = %s', (post_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Post not found'}), 404
    post_id, = result

    # Execution
    cursor.execute("""SELECT c.comment_id, u.user_id, c.comment_handle, c.timestamp, c.content, c.likes_count,
                          u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Comments c
                      JOIN Users u ON c.author_id = u.user_id
                      WHERE c.post_id = %s AND c.comment_id < %s
                      ORDER BY c.comment_id DESC
                      LIMIT %s;""",
                      (post_id, pagination_cursor, limit))
    raw_comments = cursor.fetchall()

    # Check if we follow authors
    user_ids = [row[1] for row in raw_comments]
    paste_list = ', '.join(['%s'] * len(user_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + user_ids))
        followed_set = {row[0] for row in cursor.fetchall()}
    
    # Check if we like comments
    comment_ids = [row[0] for row in raw_comments]
    paste_list = ', '.join(['%s'] * len(comment_ids))
    liked_set = set()
    if paste_list:
        cursor.execute(f"""SELECT comment_id FROM CommentLikes
                        WHERE user_id = %s AND comment_id IN ({paste_list})""",
                        tuple([g.user_id] + comment_ids))
        liked_set = {row[0] for row in cursor.fetchall()}
    cursor.close()

    # Responce construction
    new_pagination_cursor = None
    comments = []
    for raw_comment in raw_comments:
        # Comment IDs are ordered DESC, so the last one is the new pagination cursor
        new_pagination_cursor = raw_comment[0]
        author = {
            'user_handle': raw_comment[6],
            'username': raw_comment[7],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_comment[8],
            'compressed_picture': raw_comment[9],
            'bio': raw_comment[10],
            'followed': raw_comment[1] in followed_set,
            'following_count': raw_comment[11],
            'followers_count': raw_comment[12],
            'posts_count': raw_comment[13]
        }
        comments.append({
            'comment_handle': raw_comment[2],
            'timestamp': raw_comment[3],
            'content': raw_comment[4],
            'liked': raw_comment[0] in liked_set,
            'likes_count': raw_comment[5],
            'author': author
        })
    if not new_pagination_cursor:
        return jsonify({'comments': comments}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'comments': comments
    }), 200


@app.route(f'{API_PATH}/posts/<string:post_handle>/comment', methods = ['POST'])
@require_session_hard
def comment_create(post_handle):
    
    # Checking if post exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT post_id FROM Posts WHERE post_handle = %s', (post_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Post not found'}), 404
    post_id, = result

    # Make sure the comment content is correct
    if not request.is_json:
        return jsonify({'error': 'Expected application/json'}), 400
    data = request.get_json()
    content = data.get('content')
    if not content:
        cursor.close()
        return jsonify({'error': 'Missing comment content'}), 400
    if not isinstance(content, str):
        cursor.close()
        return jsonify({'error': 'Comment content needs to be a string'}), 409
    content = bleach.clean(content.strip(), tags=[], strip=True)
    if not content:
        cursor.close()
        return jsonify({'error': 'comment content can\'t be empty'}), 400
    if len(content) > 2000:
        cursor.close()
        return jsonify({'error': 'Comment too long. It should not exceed 2000 characters'}), 409
    
    # Add a comment
    result = True
    while result:
        comment_handle = generate_url_safe_string(12)
        cursor.execute('SELECT 1 FROM Comments WHERE comment_handle = %s', (comment_handle,))
        result = cursor.fetchone()
    cursor.execute('INSERT INTO Comments (comment_handle, post_id, content, author_id) VALUES (%s, %s, %s, %s);',
                   (comment_handle, post_id, content, g.user_id))
    comment_id = cursor.lastrowid
    mysql.connection.commit()

    # Return a comment object
    cursor.execute("""SELECT c.timestamp, u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Comments c
                      JOIN Users u ON u.user_id = c.author_id
                      WHERE comment_id = %s;""", (comment_id,))
    timestamp, user_handle, username, profile_picture_handle, profile_picture_blob, bio, following_count, followers_count, posts_count = cursor.fetchone()
    cursor.close()
    author = {
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': False, # we can't follow ourselves
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }
    return jsonify({
        'comment_handle': comment_handle,
        'timestamp': timestamp,
        'content': content,
        'liked': False,
        'likes_count': 0,
        'author': author
    }), 200


@app.route(f'{API_PATH}/comments/<string:comment_handle>', methods = ['DELETE'])
@require_session_hard
def comment_delete(comment_handle):
    
    # Verifying if the comments exists and if it's ours
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT author_id, comment_id FROM Comments WHERE comment_handle = %s', (comment_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Comment not found'}), 404
    author_id, comment_id = result
    if author_id != g.user_id:
        cursor.close()
        return jsonify({'error': 'You are not allowed to delete this comment'}), 403
    
    # Deleting
    cursor.execute('DELETE FROM Comments WHERE comment_id = %s;', (comment_id,))
    mysql.connection.commit()
    cursor.close()
    return jsonify({'message': 'Comment successfully deleted'}), 200


@app.route(f'{API_PATH}/comments/<string:comment_handle>/liked', methods = ['GET'])
@require_session_soft
def comment_likes_get(comment_handle):
    
    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit
    
    # Checking if comment exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT comment_id FROM Comments WHERE comment_handle = %s', (comment_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Comment not found'}), 404
    comment_id, = result

    # Execution
    cursor.execute("""SELECT l.like_id, u.user_id, u.user_handle, u.username, u.profile_picture_id,
                      u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Users u
                      JOIN CommentLikes l ON l.user_id = u.user_id
                      WHERE l.comment_id = %s AND l.like_id < %s
                      ORDER BY l.like_id DESC
                      LIMIT %s;""",
                      (comment_id, pagination_cursor, limit))
    raw_users = cursor.fetchall()

    # Response construction
    user_ids = [row[1] for row in raw_users]
    paste_list = ', '.join(['%s'] * len(user_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + user_ids))
        followed_set = {row[0] for row in cursor.fetchall()}
    cursor.close()
    new_pagination_cursor = None
    users = []
    for raw_user in raw_users:
        new_pagination_cursor = raw_user[0]
        users.append({
            'user_handle': raw_user[2],
            'username': raw_user[3],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_user[4],
            'compressed_picture': raw_user[5],
            'bio': raw_user[6],
            'followed': raw_user[1] in followed_set,
            'following_count': raw_user[7],
            'followers_count': raw_user[8],
            'posts_count': raw_user[9]
        })
    if not new_pagination_cursor:
        return jsonify({'users': users}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'users': users
    }), 200



@app.route(f'{API_PATH}/comments/<string:comment_handle>/like', methods = ['POST'])
@require_session_hard
def comment_like_create(comment_handle):

    # Checking if comment exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT comment_id, author_id FROM Comments WHERE comment_handle = %s', (comment_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Comment not found'}), 404
    comment_id, author_id = result

    # Adding a like
    try:
        cursor.execute('INSERT INTO CommentLikes (user_id, comment_id) VALUES (%s, %s);', (g.user_id, comment_id))
        mysql.connection.commit()
    except IntegrityError:
        cursor.close()
        return jsonify({'error': 'Already liked this comment'}), 409

    # Return a comment object
    cursor.execute("""SELECT c.comment_id, c.likes_count, c.content, c.timestamp, u.user_handle,
                          u.username, u.profile_picture_id, u.compressed_picture,
                          u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Comments c
                      JOIN Users u ON u.user_id = c.author_id
                      WHERE comment_id = %s;""", (comment_id,))
    comment_id, likes_count, content, timestamp, user_handle, username, profile_picture_handle,\
        profile_picture_blob, bio, following_count, followers_count, posts_count = cursor.fetchone()
    cursor.execute("""SELECT 1
                      FROM Follows
                      WHERE follower_id = %s AND followee_id = %s;""",
                      (g.user_id, author_id))
    followed = bool(cursor.fetchone())
    cursor.execute("""SELECT 1
                      FROM CommentLikes
                      WHERE user_id = %s AND comment_id = %s;""",
                      (g.user_id, comment_id))
    liked = bool(cursor.fetchone())
    cursor.close()
    author = {
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': followed,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }
    return jsonify({
        'comment_handle': comment_handle,
        'timestamp': timestamp,
        'content': content,
        'liked': liked,
        'likes_count': likes_count,
        'author': author
    }), 200


@app.route(f'{API_PATH}/comments/<string:comment_handle>/like', methods = ['DELETE'])
@require_session_hard
def comment_like_delete(comment_handle):
    
    # Checking if comment exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT comment_id, author_id FROM Comments WHERE comment_handle = %s', (comment_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'Comment not found'}), 404
    comment_id, author_id = result

    # Execute
    cursor.execute('DELETE FROM CommentLikes WHERE user_id = %s AND comment_id = %s;',
                  (g.user_id, comment_id))
    affected_rows = cursor.rowcount
    if affected_rows == 0:
        cursor.close()
        return jsonify({'error': 'You have not liked this comment'}), 409
    mysql.connection.commit()

    # Return a comment object
    cursor.execute("""SELECT c.comment_id, c.likes_count, c.content, c.timestamp, u.user_handle,
                          u.username, u.profile_picture_id, u.compressed_picture,
                          u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Comments c
                      JOIN Users u ON u.user_id = c.author_id
                      WHERE comment_id = %s""", (comment_id,))
    comment_id, likes_count, content, timestamp, user_handle, username, profile_picture_handle,\
        profile_picture_blob, bio, following_count, followers_count, posts_count = cursor.fetchone()
    cursor.execute("""SELECT 1
                      FROM Follows
                      WHERE follower_id = %s AND followee_id = %s;""",
                      (g.user_id, author_id))
    followed = bool(cursor.fetchone())
    cursor.execute("""SELECT 1
                      FROM CommentLikes
                      WHERE user_id = %s AND comment_id = %s;""",
                      (g.user_id, comment_id))
    liked = bool(cursor.fetchone())
    cursor.close()
    author = {
        'user_handle': user_handle,
        'username': username,
        'profile_picture_url': UPLOAD_FOLDER_URL + profile_picture_handle,
        'compressed_picture': profile_picture_blob,
        'bio': bio,
        'followed': followed,
        'following_count': following_count,
        'followers_count': followers_count,
        'posts_count': posts_count
    }
    return jsonify({
        'comment_handle': comment_handle,
        'timestamp': timestamp,
        'content': content,
        'liked': liked,
        'likes_count': likes_count,
        'author': author
    }), 200


@app.route(f'{API_PATH}/users/<string:user_handle>/posts', methods = ['GET'])
@require_session_soft
def get_user_posts(user_handle):

    # Checking if user exists
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT user_id FROM Users WHERE user_handle = %s', (user_handle,))
    result = cursor.fetchone()
    if not result:
        cursor.close()
        return jsonify({'error': 'User not found'}), 404
    author_id, = result

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit

    # Execution
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT p.post_id, p.author_id, p.post_handle, p.photo_id, p.compressed_photo, p.caption, p.timestamp, p.likes_count,
                          u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Posts p
                      JOIN Users u ON p.author_id = u.user_id
                      WHERE p.author_id = %s AND p.post_id < %s
                      ORDER BY p.post_id DESC
                      LIMIT %s;""",
                      (author_id, pagination_cursor, limit))
    raw_posts = cursor.fetchall()

    # Check if we follow authors
    user_ids = [row[1] for row in raw_posts]
    paste_list = ', '.join(['%s'] * len(user_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + user_ids))
        followed_set = {row[0] for row in cursor.fetchall()}

    # Check if we like posts
    post_ids = [row[0] for row in raw_posts]
    paste_list = ', '.join(['%s'] * len(post_ids))
    liked_set = set()
    if paste_list:
        cursor.execute(f"""SELECT post_id FROM PostLikes
                        WHERE user_id = %s AND post_id IN ({paste_list})""",
                        tuple([g.user_id] + post_ids))
        liked_set = {row[0] for row in cursor.fetchall()}
    cursor.close()

    # Response construction
    new_pagination_cursor = None
    posts = []
    for raw_post in raw_posts:
        # Post IDs are ordered DESC, so the last one is the new pagination cursor
        new_pagination_cursor = raw_post[0]
        author = {
            'user_handle': raw_post[8],
            'username': raw_post[9],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_post[10],
            'compressed_picture': raw_post[11],
            'bio': raw_post[12],
            'followed': raw_post[1] in followed_set,
            'following_count': raw_post[13],
            'followers_count': raw_post[14],
            'posts_count': raw_post[15]
        }
        posts.append({
            'post_handle': raw_post[2],
            'photo_url': UPLOAD_FOLDER_URL + raw_post[3],
            'compressed_photo': raw_post[4],
            'caption': raw_post[5],
            'timestamp': raw_post[6],
            'liked': raw_post[0] in liked_set,
            'likes_count': raw_post[7],
            'author': author
        })
    if not new_pagination_cursor:
        return jsonify({'posts': posts}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'posts': posts
    }), 200


@app.route(f'{API_PATH}/feed/following', methods = ['GET'])
@require_session_hard
def get_following_posts():

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit

    # Execution
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT p.post_id, p.author_id, p.post_handle, p.photo_id, p.compressed_photo, p.caption, p.timestamp, p.likes_count,
                          u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Posts p
                      JOIN Follows f ON f.followee_id = p.author_id
                      JOIN Users u ON u.user_id = p.author_id
                      WHERE f.follower_id = %s AND p.post_id < %s
                      ORDER BY p.post_id DESC
                      LIMIT %s;""",
                      (g.user_id, pagination_cursor, limit))
    raw_posts = cursor.fetchall()

    # Check if we follow authors
    user_ids = [row[1] for row in raw_posts]
    paste_list = ', '.join(['%s'] * len(user_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + user_ids))
        followed_set = {row[0] for row in cursor.fetchall()}

    # Check if we like posts
    post_ids = [row[0] for row in raw_posts]
    paste_list = ', '.join(['%s'] * len(post_ids))
    liked_set = set()
    if paste_list:
        cursor.execute(f"""SELECT post_id FROM PostLikes
                        WHERE user_id = %s AND post_id IN ({paste_list})""",
                        tuple([g.user_id] + post_ids))
        liked_set = {row[0] for row in cursor.fetchall()}
    cursor.close()

    # Response construction
    new_pagination_cursor = None
    posts = []
    for raw_post in raw_posts:
        # Post IDs are ordered DESC, so the last one is the new pagination cursor
        new_pagination_cursor = raw_post[0]
        author = {
            'user_handle': raw_post[8],
            'username': raw_post[9],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_post[10],
            'compressed_picture': raw_post[11],
            'bio': raw_post[12],
            'followed': raw_post[1] in followed_set,
            'following_count': raw_post[13],
            'followers_count': raw_post[14],
            'posts_count': raw_post[15]
        }
        posts.append({
            'post_handle': raw_post[2],
            'photo_url': UPLOAD_FOLDER_URL + raw_post[3],
            'compressed_photo': raw_post[4],
            'caption': raw_post[5],
            'timestamp': raw_post[6],
            'liked': raw_post[0] in liked_set,
            'likes_count': raw_post[7],
            'author': author
        })
    if not new_pagination_cursor:
        return jsonify({'posts': posts}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'posts': posts
    }), 200


@app.route(f'{API_PATH}/feed', methods = ['GET'])
@require_session_soft
def get_feed():

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit

    # Execution
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT p.post_id, p.author_id, p.post_handle, p.photo_id, p.compressed_photo, p.caption, p.timestamp, p.likes_count,
                          u.user_handle, u.username, u.profile_picture_id, u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Posts p
                      JOIN Users u ON u.user_id = p.author_id
                      WHERE post_id < %s
                      ORDER BY post_id DESC
                      LIMIT %s;""",
                      (pagination_cursor, limit))
    raw_posts = cursor.fetchall()

    # Check if we follow authors
    user_ids = [row[1] for row in raw_posts]
    paste_list = ', '.join(['%s'] * len(user_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + user_ids))
        followed_set = {row[0] for row in cursor.fetchall()}

    # Check if we like posts
    post_ids = [row[0] for row in raw_posts]
    paste_list = ', '.join(['%s'] * len(post_ids))
    liked_set = set()
    if paste_list:
        cursor.execute(f"""SELECT post_id FROM PostLikes
                        WHERE user_id = %s AND post_id IN ({paste_list})""",
                        tuple([g.user_id] + post_ids))
        liked_set = {row[0] for row in cursor.fetchall()}
    cursor.close()

    # Response construction
    new_pagination_cursor = None
    posts = []
    for raw_post in raw_posts:
        # Post IDs are ordered DESC, so the last one is the new pagination cursor
        new_pagination_cursor = raw_post[0]
        author = {
            'user_handle': raw_post[8],
            'username': raw_post[9],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_post[10],
            'compressed_picture': raw_post[11],
            'bio': raw_post[12],
            'followed': raw_post[1] in followed_set,
            'following_count': raw_post[13],
            'followers_count': raw_post[14],
            'posts_count': raw_post[15]
        }
        posts.append({
            'post_handle': raw_post[2],
            'photo_url': UPLOAD_FOLDER_URL + raw_post[3],
            'compressed_photo': raw_post[4],
            'caption': raw_post[5],
            'timestamp': raw_post[6],
            'liked': raw_post[0] in liked_set,
            'likes_count': raw_post[7],
            'author': author
        })
    if not new_pagination_cursor:
        return jsonify({'posts': posts}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'posts': posts
    }), 200


@app.route(f'{API_PATH}/search', methods = ['GET'])
@require_session_soft
def search_users():

    limit = request.args.get('limit', 20, type=int)
    max(min(1, limit), 100)
    query = request.args.get('q', None)
    if not query:
        return jsonify({'error': 'Missing query'}), 400
    # TODO: sanitize input

    # typesense search
    hits = client.collections['users'].documents.search({
        'q': query,
        'query_by': 'user_handle,username,bio',
        'sort_by': 'user_id:desc',
        'prefix': 'true',
        'per_page': limit
    }).get('hits', [])
    
    # We fetch users
    user_id_to_hit = {hit.get('document').get('user_id'): hit for hit in hits}
    user_ids = list(user_id_to_hit.keys())
    if len(user_ids) == 0:
        return jsonify({'count': 0, 'search_users': []}), 200
    paste_list = ', '.join(['%s'] * len(user_ids))
    cursor = mysql.connection.cursor()
    cursor.execute(f"""SELECT u.user_id, 1, u.user_handle, u.username, u.profile_picture_id,
                           u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                       FROM Users u
                       WHERE u.user_id IN ({paste_list})""",
                    tuple(user_ids))
    raw_users = cursor.fetchall()

    # Check if we follow authors
    follow_user_ids = [row[0] for row in raw_users]
    paste_list = ', '.join(['%s'] * len(follow_user_ids))
    followed_set = set()
    if paste_list:
        cursor.execute(f"""SELECT followee_id FROM Follows
                        WHERE follower_id = %s AND followee_id IN ({paste_list})""",
                        tuple([g.user_id] + follow_user_ids))
        followed_set = {row[0] for row in cursor.fetchall()}
    cursor.close()

    # Response construction
    search_users = []
    for raw_user in sorted(raw_users, key=lambda x: user_ids.index(x[0])):
        user = {
            'user_handle': raw_user[2],
            'username': raw_user[3],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_user[4],
            'compressed_picture': raw_user[5],
            'bio': raw_user[6],
            'followed': raw_user[0] in followed_set,
            'following_count': raw_user[7],
            'followers_count': raw_user[8],
            'posts_count': raw_user[9]
        }
        search_users.append({
            'marked_user_handle': user_id_to_hit.get(raw_user[0]).get('highlight').get('user_handle', {}).get('snippet'),
            'marked_username': user_id_to_hit.get(raw_user[0]).get('highlight').get('username', {}).get('snippet'),
            'marked_bio': user_id_to_hit.get(raw_user[0]).get('highlight').get('bio', {}).get('snippet'),
            'user': user
        })
    return jsonify({
        'count': len(search_users),
        'search_users': search_users
    }), 200


# Meant for dubugging
@app.route(f'{API_PATH}/users', methods = ['GET'])
@require_session_soft
def get_user_list():

    if not DEBUG_MODE:
        return jsonify({'error': 'Endpoint is only available for debugging'}), 403

    # Pagination business
    pagination_cursor, limit = get_pagination_arguments()
    if limit == 400: # hacky but should work
        return pagination_cursor, limit
    
    # Execution
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT u.user_id, 1, u.user_handle, u.username, u.profile_picture_id,
                          u.compressed_picture, u.bio, u.following_count, u.followers_count, u.posts_count
                      FROM Users u
                      WHERE u.user_id < %s
                      ORDER BY u.user_id DESC
                      LIMIT %s;""",
                      (pagination_cursor, limit))
    raw_users = cursor.fetchall()
    cursor.close()

    # Response construction
    new_pagination_cursor = None
    users = []
    for raw_user in raw_users:
        new_pagination_cursor = raw_user[0]
        users.append({
            'user_handle': raw_user[2],
            'username': raw_user[3],
            'profile_picture_url': UPLOAD_FOLDER_URL + raw_user[4],
            'compressed_picture': raw_user[5],
            'bio': raw_user[6],
            'followed': False, # normally this requires an account
            'following_count': raw_user[7],
            'followers_count': raw_user[8],
            'posts_count': raw_user[9]
        })
    if not new_pagination_cursor:
        return jsonify({'users': users}), 200
    new_pagination_cursor_bytes = str(new_pagination_cursor).encode()
    new_pagination_cursor_string = cipher.encrypt(new_pagination_cursor_bytes).decode()
    return jsonify({
        'cursor': new_pagination_cursor_string,
        'users': users
    }), 200



def init_db():
    init_statements = """CREATE TABLE IF NOT EXISTS Users (
    user_id int PRIMARY KEY AUTO_INCREMENT,
    user_handle varchar(64) UNIQUE NOT NULL,
    password_hash varchar(256) NOT NULL,
    username varchar(64) NOT NULL,
    profile_picture_id varchar(64) NOT NULL,
    compressed_picture TEXT NOT NULL, /* for thumbnails, 128x128px, meant to be around 4kB */
    bio varchar(256),
    followers_count int NOT NULL DEFAULT 0,
    following_count int NOT NULL DEFAULT 0,
    posts_count int NOT NUll DEFAULT 0
);

CREATE INDEX idx_users_user_id ON Users(user_id);

CREATE INDEX idx_users_user_handle ON Users(user_handle);

CREATE INDEX idx_users_user_handle_user_id ON Users(user_handle, user_id);

CREATE TABLE IF NOT EXISTS Sessions (
    token varchar(64) PRIMARY KEY,
    user_id int NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
);

CREATE INDEX idx_sessions_user_id ON Sessions(user_id);

CREATE INDEX idx_sessions_token ON Sessions(token);

CREATE INDEX idx_sessions_user_id_token ON Sessions(user_id, token);

CREATE TABLE IF NOT EXISTS DiscordOAUTH2 (
    discord_id varchar(64) PRIMARY KEY,
    user_id int NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
)

CREATE INDEX idx_discordoauth2_discord_id ON DiscordOAUTH2(discord_id);

CREATE INDEX idx_discordoauth2_user_id ON DiscordOAUTH2(user_id);

CREATE TABLE IF NOT EXISTS RobloxOAUTH2 (
    roblox_sub varchar(64) PRIMARY KEY,
    user_id int NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
)

CREATE INDEX idx_robloxoauth2_roblox_sub ON RobloxOAUTH2(roblox_sub);

CREATE INDEX idx_robloxoauth2_user_id ON RobloxOAUTH2(user_id);

CREATE TABLE IF NOT EXISTS PayPalOAUTH2 (
    paypal_sub varchar(64) PRIMARY KEY,
    user_id int NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
)

CREATE INDEX idx_paypaloauth2_paypal_sub ON PayPalOAUTH2(paypal_sub);

CREATE INDEX idx_paypaloauth2_user_id ON PayPalOAUTH2(user_id);

CREATE TABLE IF NOT EXISTS Follows (
    follow_id int PRIMARY KEY AUTO_INCREMENT, /* for pagination */
    follower_id int NOT NULL,
    followee_id int NOT NULL,
    UNIQUE(follower_id, followee_id),
    FOREIGN KEY (follower_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (followee_id) REFERENCES Users(user_id) ON DELETE CASCADE
);

CREATE INDEX idx_follows_follower_id_followee_id ON Follows (follower_id, followee_id);

CREATE INDEX idx_follows_follower_id_follow_id ON Follows (follower_id, follow_id);

CREATE INDEX idx_follows_followee_id_follow_id ON Follows (followee_id, follow_id);

CREATE TABLE IF NOT EXISTS Posts (
    post_id int PRIMARY KEY AUTO_INCREMENT,
    post_handle varchar(8) UNIQUE NOT NULL,
    photo_id varchar(64) NOT NULL,
    compressed_photo TEXT NOT NULL, /* for thumbnails, 384x384px, meant to be around 10 kB */
    caption TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    author_id int NOT NULL,
    likes_count int NOT NUll DEFAULT 0,
    FOREIGN KEY (author_id) REFERENCES Users(user_id) ON DELETE CASCADE
);

CREATE INDEX idx_posts_post_id ON Posts(post_id);

CREATE INDEX idx_posts_post_handle ON Posts(post_handle);

CREATE INDEX idx_posts_author_id_post_id ON Posts(author_id, post_id);

CREATE TABLE IF NOT EXISTS PostLikes (
    like_id int PRIMARY KEY AUTO_INCREMENT, /* for pagination */
    user_id int NOT NULL,
    post_id int NOT NULL,
    UNIQUE(user_id, post_id),
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (post_id) REFERENCES Posts(post_id) ON DELETE CASCADE
);

CREATE INDEX idx_postlikes_post_id_like_id ON PostLikes(post_id, like_id);

CREATE INDEX idx_postlikes_user_id_post_id ON PostLikes(user_id, post_id);

CREATE TABLE IF NOT EXISTS Comments (
    comment_id int PRIMARY KEY AUTO_INCREMENT,
    comment_handle varchar(12) UNIQUE NOT NULL,
    post_id int NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    content TEXT NOT NULL,
    author_id int NOT NULL,
    likes_count int NOT NULL DEFAULT 0,
    FOREIGN KEY (post_id) REFERENCES Posts(post_id) ON DELETE CASCADE,
    FOREIGN KEY (author_id) REFERENCES Users(user_id) ON DELETE CASCADE
);

CREATE INDEX idx_comments_comment_id ON Comments(comment_id);

CREATE INDEX idx_comments_comment_handle ON Comments(comment_handle);

CREATE INDEX idx_comments_post_id_comment_id ON Comments(post_id, comment_id);

CREATE TABLE IF NOT EXISTS CommentLikes (
    like_id int PRIMARY KEY AUTO_INCREMENT, /* for pagination */
    user_id int NOT NULL,
    comment_id int NOT NULL,
    UNIQUE(user_id, comment_id),
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (comment_id) REFERENCES Comments(comment_id) ON DELETE CASCADE
);

CREATE INDEX idx_commentLikes_post_id_like_id ON CommentLikes(comment_id, like_id);

CREATE INDEX idx_commentlikes_user_id_comment_id ON CommentLikes(user_id, comment_id);

DROP TRIGGER IF EXISTS increment_posts_count;

CREATE TRIGGER increment_posts_count
AFTER INSERT ON Posts
FOR EACH ROW
BEGIN
    UPDATE Users
    SET posts_count = posts_count + 1
    WHERE user_id = NEW.author_id;
END;

DROP TRIGGER IF EXISTS decrement_posts_count;

CREATE TRIGGER decrement_posts_count
AFTER DELETE ON Posts
FOR EACH ROW
BEGIN
    UPDATE Users
    SET posts_count = posts_count - 1
    WHERE user_id = OLD.author_id;
END;

DROP TRIGGER IF EXISTS increment_follows;

CREATE TRIGGER increment_follows
AFTER INSERT ON Follows
FOR EACH ROW
BEGIN
    UPDATE Users
    SET followers_count = followers_count + 1
    WHERE user_id = NEW.followee_id;
    UPDATE Users
    SET following_count = following_count + 1
    WHERE user_id = NEW.follower_id; 
END;

DROP TRIGGER IF EXISTS decrement_follows;

CREATE TRIGGER decrement_follows
AFTER DELETE ON Follows
FOR EACH ROW
BEGIN
    UPDATE Users
    SET followers_count = followers_count - 1
    WHERE user_id = OLD.followee_id;
    UPDATE Users
    SET following_count = following_count - 1
    WHERE user_id = OLD.follower_id; 
END;

DROP TRIGGER IF EXISTS increment_post_likes;

CREATE TRIGGER increment_post_likes
AFTER INSERT ON PostLikes
FOR EACH ROW
BEGIN
    UPDATE Posts
    SET likes_count = likes_count + 1
    WHERE post_id = NEW.post_id;
END;

DROP TRIGGER IF EXISTS decrement_post_likes;

CREATE TRIGGER decrement_post_likes
AFTER DELETE ON PostLikes
FOR EACH ROW
BEGIN
    UPDATE Posts
    SET likes_count = likes_count - 1
    WHERE post_id = OLD.post_id;
END;

DROP TRIGGER IF EXISTS increment_comment_likes;

CREATE TRIGGER increment_comment_likes
AFTER INSERT ON CommentLikes
FOR EACH ROW
BEGIN
    UPDATE Comments
    SET likes_count = likes_count + 1
    WHERE comment_id = NEW.comment_id;
END;

DROP TRIGGER IF EXISTS decrement_comment_likes;

CREATE TRIGGER decrement_comment_likes
AFTER DELETE ON CommentLikes
FOR EACH ROW
BEGIN
    UPDATE Comments
    SET likes_count = likes_count - 1
    WHERE comment_id = OLD.comment_id;
END;""".split('\n\n')
    cursor = mysql.connection.cursor()
    for statement in init_statements:
        try:
            cursor.execute(statement)
        except OperationalError as e:
            if "Duplicate key name" in str(e):
                pass  # Index already exists. That's ok
            else:
                raise
    mysql.connection.commit()
    cursor.close()


if __name__ == '__main__':
    with app.app_context():
        init_db()
        schema = {
            "name": "users",
            "fields": [
                {"name": "id", "type": "string"},
                {"name": "user_id", "type": "int32"},
                {"name": "user_handle", "type": "string"},
                {"name": "username", "type": "string"},
                {"name": "bio", "type": "string", "optional": True}
            ],
            "default_sorting_field": "user_id"
        }

        # Create collection
        
        try:
            client.collections['users'].delete()    
        except Exception as e:
            print("Collection users doesn't exist:", e)
        client.collections.create(schema)
        
        # Fill the collection
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT user_id as id, user_id, user_handle, username, bio FROM Users")
        rows = cursor.fetchall()
        mysql.connection.commit()
        cursor.close()
        for row in rows:
            row.update({'id': str(row.get('id'))})
            client.collections['users'].documents.upsert(row)

    app.run(host="127.0.0.1", port=5003, debug=DEBUG_MODE)
