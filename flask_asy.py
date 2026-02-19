import os
import uuid
import sqlite3
import base64
import json
import string
import random
from datetime import datetime, timedelta
from flask import Flask, render_template, request, jsonify
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_OAEP
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

app = Flask(__name__)
# ---------- FILE PATHS (Absolute) ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "secure_messages.db")
SALT_FILE = os.path.join(BASE_DIR, "master_salt.bin")
MASTER_JSON = os.path.join(BASE_DIR, "master.json")
PRIVATE_JSON = os.path.join(BASE_DIR, "private.json")

# ---------- SECURITY ENGINE ----------

def get_salt():
    if not os.path.exists(SALT_FILE):
        salt = os.urandom(16)
        with open(SALT_FILE, "wb") as f:
            f.write(salt)
    else:
        with open(SALT_FILE, "rb") as f:
            salt = f.read()
    return salt

def derive_key(password, salt):
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
        backend=default_backend()
    )
    return kdf.derive(password.encode())

def encrypt_private_key(private_key_str, master_password):
    salt = get_salt()
    key = derive_key(master_password, salt)
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, private_key_str.encode(), None)
    return base64.b64encode(nonce + ciphertext).decode()

def decrypt_private_key(encrypted_priv_key_b64, master_password):
    try:
        salt = get_salt()
        key = derive_key(master_password, salt)
        data = base64.b64decode(encrypted_priv_key_b64)
        nonce = data[:12]
        ciphertext = data[12:]
        aesgcm = AESGCM(key)
        decrypted = aesgcm.decrypt(nonce, ciphertext, None)
        return decrypted.decode()
    except Exception:
        return None

# ---------- DATABASE & CONFIG SETUP ----------

def get_universal_key(increment=False):
    def generate_new_key():
        chars = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(random.choice(chars) for _ in range(16))

    if os.path.exists(MASTER_JSON):
        with open(MASTER_JSON, "r") as f:
            data = json.load(f)
        
        updated = False
        if "usage_count" not in data:
            data["usage_count"] = 0
            updated = True

        if increment:
            data["usage_count"] += 1
            if data["usage_count"] > 5:
                data["universal_master_key"] = generate_new_key()
                data["usage_count"] = 1
            updated = True
            
        if updated:
            with open(MASTER_JSON, "w") as f:
                json.dump(data, f)
        
        return data.get("universal_master_key")
    else:
        key = generate_new_key()
        data = {"universal_master_key": key, "usage_count": 0}
        if increment:
            data["usage_count"] = 1
        with open(MASTER_JSON, "w") as f:
            json.dump(data, f)
        return key

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS messages
                 (id TEXT PRIMARY KEY, 
                  encrypted_msg TEXT, 
                  encrypted_key TEXT, 
                  universal_key_blob TEXT,
                  created_at TIMESTAMP, 
                  expires_at TIMESTAMP,
                  is_used INTEGER DEFAULT 0)''')
    
    # Check if universal_key_blob column exists (for migration)
    c.execute("PRAGMA table_info(messages)")
    columns = [col[1] for col in c.fetchall()]
    if 'universal_key_blob' not in columns:
        c.execute("ALTER TABLE messages ADD COLUMN universal_key_blob TEXT")
        
    conn.commit()
    conn.close()
    
    # Initialize the universal key silently
    get_universal_key()

def cleanup_expired():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM messages WHERE expires_at < ? OR is_used = 1", (datetime.now(),))
    conn.commit()
    conn.close()

# ---------- ROUTES ----------

@app.route('/')
def index():
    return render_template('index.html')

# PRIVATE_JSON is now defined above with an absolute path

def save_private_key(msg_id, private_key_pem):
    # Strip PEM headers and footers, and remove newlines for "clean" storage
    clean_key = private_key_pem.replace("-----BEGIN RSA PRIVATE KEY-----", "") \
                               .replace("-----END RSA PRIVATE KEY-----", "") \
                               .replace("\n", "").replace("\r", "").strip()
    
    data = {}
    if os.path.exists(PRIVATE_JSON):
        with open(PRIVATE_JSON, "r") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = {}
    
    data[msg_id] = clean_key
    with open(PRIVATE_JSON, "w") as f:
        json.dump(data, f, indent=4)

@app.route('/api/encrypt', methods=['POST'])
def encrypt():
    data = request.json
    message = data.get('message')
    master_password = data.get('master_password') # The "Public Key" from UI
    ttl = int(data.get('ttl', 60))

    if not message:
        return jsonify({"error": "Message required"}), 400

    # 1. Generate RSA Pair
    key = RSA.generate(2048)
    public_key = key.publickey()
    private_key_pem = key.export_key().decode()

    # 2. Encrypt Message with Public Key
    cipher_rsa = PKCS1_OAEP.new(public_key)
    encrypted_msg = base64.b64encode(cipher_rsa.encrypt(message.encode())).decode()

    # 3. Store Metadata and Private Key
    msg_id = str(uuid.uuid4())
    save_private_key(msg_id, private_key_pem)

    # 4. Optional: Encrypt Private Key with Master Password for backup
    encrypted_priv_key_b64 = "PROTECTED"
    if master_password:
        encrypted_priv_key_b64 = encrypt_private_key(private_key_pem, master_password)

    # 5. Backup with Universal Master Key (Rotates every 5 uses)
    # Increment usage count here
    universal_master_key = get_universal_key(increment=True)
    universal_key_blob = encrypt_private_key(private_key_pem, universal_master_key)

    expires_at = datetime.now() + timedelta(minutes=ttl)
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO messages (id, encrypted_msg, encrypted_key, universal_key_blob, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
              (msg_id, encrypted_msg, encrypted_priv_key_b64, universal_key_blob, datetime.now(), expires_at))
    conn.commit()
    conn.close()

    return jsonify({
        "message_id": msg_id,
        "encrypted_message": encrypted_msg,
        "expires_at": expires_at.strftime("%Y-%m-%d %H:%M:%S")
    })

@app.route('/api/decrypt', methods=['POST'])
def decrypt():
    data = request.json
    msg_id = data.get('message_id')
    private_key_pem = data.get('private_key') # User pastes from private.json
    master_password = data.get('master_password') # Alternative: passphrase
    provided_blob = data.get('encrypted_message')

    if not msg_id:
        return jsonify({"error": "Message ID required"}), 400

    cleanup_expired()

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT encrypted_msg, encrypted_key, is_used FROM messages WHERE id = ?", (msg_id,))
    row = c.fetchone()
    
    if not row:
        conn.close()
        return jsonify({"error": "Message metadata not found or expired"}), 404

    db_msg_b64, db_enc_priv_key, is_used = row
    if is_used:
        conn.close()
        return jsonify({"error": "Message already used (Single-use enforcement)"}), 403
    
    # Resolve the Private Key string
    final_private_key = None
    if private_key_pem:
        final_private_key = private_key_pem
    elif master_password and db_enc_priv_key != "PROTECTED":
        final_private_key = decrypt_private_key(db_enc_priv_key, master_password)
    
    if not final_private_key:
        conn.close()
        return jsonify({"error": "Private Key PEM or valid Master Password required"}), 401

    # Use provided blob if available, otherwise fallback to DB
    final_msg_b64 = provided_blob if provided_blob else db_msg_b64

    try:
        # Decrypt Message
        # If headers are missing, add them back for RSA.import_key
        key_to_import = final_private_key
        if "-----BEGIN RSA PRIVATE KEY-----" not in key_to_import:
            # Reconstruct PEM format: add headers and wrap at 64 chars (standard PEM)
            # Actually, RSA.import_key is often smart enough or we can just wrap it
            key_to_import = "-----BEGIN RSA PRIVATE KEY-----\n" + key_to_import + "\n-----END RSA PRIVATE KEY-----"
        
        private_key_obj = RSA.import_key(key_to_import)
        cipher_rsa = PKCS1_OAEP.new(private_key_obj)
        decrypted_msg = cipher_rsa.decrypt(base64.b64decode(final_msg_b64)).decode()

        # Mark as used
        c.execute("UPDATE messages SET is_used = 1 WHERE id = ?", (msg_id,))
        conn.commit()
        conn.close()

        return jsonify({"message": decrypted_msg})
    except Exception as e:
        conn.close()
        return jsonify({"error": "Decryption failed - possibly invalid key or corrupted blob"}), 500

if __name__ == '__main__':
    init_db()
    # use_reloader=False stops the 'crazy' scanning of your Python libraries
    app.run(debug=True, use_reloader=False, threaded=True, port=8000)
