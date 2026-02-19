// MATRIX EFFECT
const canvas = document.getElementById('matrixCanvas');
const ctx = canvas.getContext('2d');

canvas.width = window.innerWidth;
canvas.height = window.innerHeight;

const latin = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const nums = '0123456789';
const symbols = '$+-*/=%"\'#&_(),.;:?!\\|{}<>[]^~';
const alphabet = latin + nums + symbols;

const fontSize = 16;
const columns = canvas.width / fontSize;

const rainDrops = [];

for (let x = 0; x < columns; x++) {
    rainDrops[x] = 1;
}

function drawMatrix() {
    ctx.fillStyle = 'rgba(0, 0, 0, 0.05)';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.fillStyle = '#0F0';
    ctx.font = fontSize + 'px monospace';

    for (let i = 0; i < rainDrops.length; i++) {
        const text = alphabet.charAt(Math.floor(Math.random() * alphabet.length));
        ctx.fillText(text, i * fontSize, rainDrops[i] * fontSize);

        if (rainDrops[i] * fontSize > canvas.height && Math.random() > 0.975) {
            rainDrops[i] = 0;
        }
        rainDrops[i]++;
    }
}

setInterval(drawMatrix, 30);

window.addEventListener('resize', () => {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
});

// API HANDLERS
async function handleEncrypt() {
    const msg = document.getElementById('encryptMsg').value;
    const pwd = document.getElementById('encryptMasterKey').value;
    const ttl = document.getElementById('encryptTTL').value;
    const output = document.getElementById('encryptOutput');

    if (!msg) {
        output.innerHTML = '<span class="output-error">ERROR: MESSAGE_REQUIRED</span>';
        return;
    }

    output.innerHTML = 'EXECUTING_ENCRYPTION_PROTOCOL...';

    try {
        const response = await fetch('/api/encrypt', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: msg, master_password: pwd, ttl: ttl })
        });

        const data = await response.json();

        if (response.ok) {
            const modalBody = document.getElementById('modalBody');
            modalBody.innerHTML = `
                <span class="output-msg">SUCCESS_ENCRYPTION_COMPLETE</span><br><br>
                MESSAGE_ID: <span class="output-id" style="font-size:1.1rem;">${data.message_id}</span><br><br>
                ENCRYPTED_BLOB:<br>
                <div style="background:rgba(0,0,0,0.5); padding:10px; border:1px dashed var(--dim-green); margin-top:5px; font-size:0.7rem;">
                    ${data.encrypted_message}
                </div><br>
                EXPIRES_AT: <span style="color:#fff;">${data.expires_at}</span><br><br>
                <button onclick="copyBlob('${data.encrypted_message}')" style="font-size:0.8rem; padding:0.5rem; width:100%; border-style:dashed;">[ COPY_ENCRYPTED_DATA ]</button>
            `;
            document.getElementById('encryptModal').style.display = 'flex';
            output.innerHTML = '<span class="output-msg">CLEANUP_PENDING... MODAL_DEPLOYED</span>';
        } else {
            output.innerHTML = `<span class="output-error">ERROR: ${data.error}</span>`;
        }
    } catch (err) {
        output.innerHTML = `<span class="output-error">ERROR: CONNECTION_FAILED</span>`;
    }
}

async function handleDecrypt() {
    const id = document.getElementById('decryptId').value;
    const blob = document.getElementById('decryptBlob').value;
    const privKey = document.getElementById('decryptPrivateKey').value;
    const output = document.getElementById('decryptOutput');

    if (!id) {
        output.innerHTML = '<span class="output-error">ERROR: MESSAGE_ID_REQUIRED</span>';
        return;
    }

    output.innerHTML = 'ATTEMPTING_DECRYPTION_PROTOCOL...';

    try {
        const response = await fetch('/api/decrypt', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message_id: id,
                encrypted_message: blob,
                private_key: privKey
            })
        });

        const data = await response.json();

        if (response.ok) {
            output.innerHTML = `
                <span class="output-msg">DECRYPTION_SUCCESSFUL</span><br>
                ORIGINAL_MESSAGE><br>
                <div class="decrypted-text">${data.message}</div>
            `;
        } else {
            output.innerHTML = `<span class="output-error">ERROR: ${data.error}</span>`;
        }
    } catch (err) {
        output.innerHTML = `<span class="output-error">ERROR: DECRYPTION_PROTOCOL_FAILURE</span>`;
    }
}

// TOGGLE PASSWORD VISIBILITY
function togglePassword(inputId, btn) {
    const input = document.getElementById(inputId);
    if (input.type === 'password') {
        input.type = 'text';
        btn.innerHTML = '[ HIDE ]';
    } else {
        input.type = 'password';
        btn.innerHTML = '[ VIEW ]';
    }
}

function closeModal() {
    document.getElementById('encryptModal').style.display = 'none';
}

// ANTI-SCREENSHOT & SECURITY MEASURES

// 1. Block Context Menu
document.addEventListener('contextmenu', event => event.preventDefault());

// 2. Block Keyboard Shortcuts
document.addEventListener('keydown', (e) => {
    // PrintScreen (Often cannot be fully blocked, but we try)
    if (e.key === 'PrintScreen') {
        copyToClipboard("RESTRICTED_ACCESS");
        alert("SECURITY_ALERT: SCREENSHOT_ATTEMPT_DETECTED");
        e.preventDefault();
    }

    // Ctrl+P (Print), Ctrl+S (Save), Ctrl+Shift+S (Snippet), Ctrl+Shift+I (DevTools - optional)
    if (
        (e.ctrlKey && (e.key === 'p' || e.key === 'P')) ||
        (e.ctrlKey && (e.key === 's' || e.key === 'S')) ||
        (e.ctrlKey && e.shiftKey && (e.key === 's' || e.key === 'S')) ||
        (e.ctrlKey && e.shiftKey && (e.key === 'i' || e.key === 'I'))
    ) {
        e.preventDefault();
        alert("SECURITY_PROTOCOL: ACTION_BLOCKED");
    }
});

// 3. Blur on Focus Loss
window.addEventListener('blur', () => {
    document.body.classList.add('blur-filter');
    document.title = "RESTRICTED // ASYM";
});

window.addEventListener('focus', () => {
    document.body.classList.remove('blur-filter');
    document.title = "ASYM | SECURED CRYPTO CONSOLE";
});

// Helper to overwrite clipboard
function copyToClipboard(text) {
    if (navigator.clipboard) {
        navigator.clipboard.writeText(text).catch(err => { });
    }
}

function copyBlob(blob) {
    copyToClipboard(blob);
    alert("ENCRYPTED_DATA_COPIED_TO_CLIPBOARD");
}
